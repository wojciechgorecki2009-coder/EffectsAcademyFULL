import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  Check,
  Loader2,
  Maximize,
  Minimize,
  Pause,
  Play,
  RotateCcw,
  RotateCw,
  Settings2,
  Volume1,
  Volume2,
  VolumeX,
} from "lucide-react";
import { FILE_BASE, api } from "@/lib/api";
import { EASE_OUT, SPRING_SNAPPY } from "@/lib/motion";
import { playWithoutAddress } from "@/components/ProtectedMedia";

/*
 * The site's own player for Premium videos.
 *
 * Uploaded and Google Drive videos ("file"): the file never has a public URL.
 * The API hands out a short-lived pass tied to the signed-in account, the
 * video streams in small pieces, and the viewer's email drifts faintly over
 * the picture so a screen recording can be traced. Lower-quality copies are
 * made in the background and picked from the quality menu (or automatically).
 *
 * YouTube videos play through YouTube's official embed with the site's
 * controls underneath. YouTube doesn't allow anything drawn on top of its
 * player and no longer lets sites choose the quality, so there is no
 * watermark and the quality menu shows YouTube's automatic choice.
 */

const MAX_RECOVERIES = 4;
// Spots the watermark drifts between (percent of the frame).
const WATERMARK_SPOTS = [
  [8, 10], [62, 14], [34, 46], [70, 62], [12, 72], [46, 24], [24, 58], [58, 80],
];

function formatTime(seconds) {
  if (!Number.isFinite(seconds) || seconds < 0) return "0:00";
  const total = Math.floor(seconds);
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = String(total % 60).padStart(2, "0");
  return h ? `${h}:${String(m).padStart(2, "0")}:${s}` : `${m}:${s}`;
}

function errorMessage(err) {
  const status = err?.response?.status;
  if (status === 402) return "This video is for Premium members.";
  if (status === 428) return "Accept the Premium Asset Licence on the Premium page to watch.";
  if (status === 401) return "Sign in to watch this video.";
  return err?.response?.data?.detail || "This video couldn't be loaded.";
}

function handlePlayerKeys(event, actions) {
  const keys = {
    " ": actions.toggle,
    k: actions.toggle,
    ArrowLeft: () => actions.seekBy(-5),
    ArrowRight: () => actions.seekBy(5),
    j: () => actions.seekBy(-10),
    l: () => actions.seekBy(10),
    ArrowUp: () => actions.nudgeVolume(0.1),
    ArrowDown: () => actions.nudgeVolume(-0.1),
    m: actions.toggleMute,
    f: actions.toggleFullscreen,
  };
  const action = keys[event.key] || keys[event.key?.toLowerCase?.()];
  if (!action) return false;
  event.preventDefault();
  event.stopPropagation();
  action();
  return true;
}

function useFullscreen(ref) {
  const [fullscreen, setFullscreen] = useState(false);
  useEffect(() => {
    const onChange = () => setFullscreen(document.fullscreenElement === ref.current);
    document.addEventListener("fullscreenchange", onChange);
    return () => document.removeEventListener("fullscreenchange", onChange);
  }, [ref]);
  const toggle = useCallback((fallbackVideo) => {
    const wrap = ref.current;
    if (!wrap) return;
    if (document.fullscreenElement) {
      document.exitFullscreen?.().catch(() => {});
    } else if (wrap.requestFullscreen) {
      wrap.requestFullscreen().catch(() => {});
    } else if (fallbackVideo?.webkitEnterFullscreen) {
      // iPhone only allows its native fullscreen player.
      fallbackVideo.webkitEnterFullscreen();
    }
  }, [ref]);
  return [fullscreen, toggle];
}

/* ---------- quality choice ---------- */

const effectiveHeight = (quality, sourceHeight) => (quality.original ? sourceHeight || 2160 : quality.height);

// Smallest copy that still looks sharp at the player's size, lowest on data saver.
function pickAutoQuality(qualities, sourceHeight, element) {
  if (!qualities.length) return 0;
  if (qualities.length === 1) return qualities[0].height;
  const ascending = [...qualities].sort((a, b) => effectiveHeight(a, sourceHeight) - effectiveHeight(b, sourceHeight));
  const connection = typeof navigator !== "undefined" ? navigator.connection : null;
  if (connection?.saveData || /(^|-)2g$/.test(connection?.effectiveType || "")) return ascending[0].height;
  const target = (element?.clientHeight || 480) * Math.min(window.devicePixelRatio || 1, 2);
  const fit = ascending.find((quality) => effectiveHeight(quality, sourceHeight) >= target * 0.9);
  return (fit || ascending[ascending.length - 1]).height;
}

/* ---------- entry ---------- */

export default function PremiumVideoPlayer({ asset, poster = null, onView }) {
  const [pass, setPass] = useState(null);
  const [failure, setFailure] = useState("");
  const viewed = useRef(false);

  const requestPass = useCallback(async () => {
    const { data } = await api.post(`/assets/${asset.id}/stream-token`);
    setPass(data);
    return data;
  }, [asset.id]);

  useEffect(() => {
    let cancelled = false;
    requestPass().catch((err) => {
      if (!cancelled) setFailure(errorMessage(err));
    });
    return () => {
      cancelled = true;
    };
  }, [requestPass]);

  const recordView = useCallback(() => {
    if (viewed.current) return;
    viewed.current = true;
    api.post(`/assets/${asset.id}/view`)
      .then(({ data }) => typeof data?.view_count === "number" && onView?.(data.view_count))
      .catch(() => {});
  }, [asset.id, onView]);

  if (!pass) {
    return (
      <div className="relative isolate aspect-video w-full overflow-hidden rounded-2xl bg-black shadow-[var(--shadow-card)]">
        {poster ? <div className="no-save pointer-events-none absolute inset-0 opacity-50">{poster}</div> : null}
        <div className="absolute inset-0 flex items-center justify-center p-6 text-center">
          {failure ? (
            <p className="max-w-sm text-[14px] leading-relaxed text-white/85">{failure}</p>
          ) : (
            <Loader2 className="h-10 w-10 animate-spin text-white/80" />
          )}
        </div>
      </div>
    );
  }

  if (pass.kind === "youtube") {
    return <YouTubeFramePlayer asset={asset} videoId={pass.youtube_id} onView={recordView} />;
  }
  return <FilePlayer asset={asset} pass={pass} requestPass={requestPass} poster={poster} onView={recordView} />;
}

/* ---------- uploaded / Drive videos ---------- */

function FilePlayer({ asset, pass, requestPass, poster, onView }) {
  const wrapRef = useRef(null);
  const videoRef = useRef(null);
  const hideTimer = useRef(0);
  const recoveries = useRef(0);
  const resumeAt = useRef(null);
  const stalls = useRef([]);
  const seeking = useRef(false);

  const [failure, setFailure] = useState("");
  const [playing, setPlaying] = useState(false);
  const [waiting, setWaiting] = useState(true);
  const [current, setCurrent] = useState(0);
  const [duration, setDuration] = useState(0);
  const [buffered, setBuffered] = useState(0);
  const [volume, setVolume] = useState(1);
  const [muted, setMuted] = useState(false);
  const [chrome, setChrome] = useState(true);
  const [hold, setHold] = useState(false);
  const [spot, setSpot] = useState(0);
  const [flash, setFlash] = useState(null);
  const [choice, setChoice] = useState("auto");
  const [autoHeight, setAutoHeight] = useState(null);
  const [fullscreen, toggleFullscreenRaw] = useFullscreen(wrapRef);

  const qualities = useMemo(
    () => (pass.qualities?.length ? pass.qualities : [{ height: 0, label: "Original", original: true }]),
    [pass.qualities]
  );
  const sourceHeight = pass.source_height || 0;

  // Decide the automatic quality before the video element first loads.
  useLayoutEffect(() => {
    setAutoHeight((value) => (value === null ? pickAutoQuality(qualities, sourceHeight, wrapRef.current) : value));
  }, [qualities, sourceHeight]);

  const active = choice === "auto" ? autoHeight : choice;
  const src = active === null ? "" : `${FILE_BASE}${pass.url}${active ? `&q=${active}` : ""}`;

  // The stream's address is taken off the element, so it isn't there to copy in the page.
  useEffect(() => {
    if (src && videoRef.current) playWithoutAddress(videoRef.current, src);
  }, [src]);

  const rememberPosition = () => {
    const video = videoRef.current;
    resumeAt.current = { time: video?.currentTime || 0, play: video ? !video.paused : true };
  };

  const chooseQuality = (next) => {
    const nextActive = next === "auto" ? pickAutoQuality(qualities, sourceHeight, wrapRef.current) : next;
    if (nextActive !== active) {
      rememberPosition();
      setWaiting(true);
    }
    if (next === "auto") setAutoHeight(nextActive);
    setChoice(next);
    stalls.current = [];
  };

  // In full screen, Auto steps up to a sharper copy if there is one.
  useEffect(() => {
    if (choice !== "auto" || autoHeight === null) return;
    const next = pickAutoQuality(qualities, sourceHeight, wrapRef.current);
    if (fullscreen && effectiveHeight({ height: next, original: next === 0 }, sourceHeight) > effectiveHeight({ height: autoHeight, original: autoHeight === 0 }, sourceHeight)) {
      rememberPosition();
      setAutoHeight(next);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fullscreen]);

  useEffect(() => {
    const id = setInterval(() => setSpot((i) => (i + 1 + Math.floor(Math.random() * 3)) % WATERMARK_SPOTS.length), 7000);
    return () => clearInterval(id);
  }, []);

  useEffect(() => () => clearTimeout(hideTimer.current), []);

  const wake = useCallback(() => {
    setChrome(true);
    clearTimeout(hideTimer.current);
    hideTimer.current = setTimeout(() => {
      if (videoRef.current && !videoRef.current.paused) setChrome(false);
    }, 2600);
  }, []);

  const toggle = useCallback(() => {
    const video = videoRef.current;
    if (!video || failure) return;
    if (video.paused) {
      video.play().catch(() => {});
      setFlash({ kind: "play", key: Date.now() });
    } else {
      video.pause();
      setFlash({ kind: "pause", key: Date.now() });
    }
    wake();
  }, [failure, wake]);

  const seekTo = useCallback((time) => {
    const video = videoRef.current;
    if (!video || !Number.isFinite(video.duration)) return;
    video.currentTime = Math.max(0, Math.min(video.duration, time));
    setCurrent(video.currentTime);
  }, []);

  const seekBy = useCallback((delta) => {
    const video = videoRef.current;
    if (!video) return;
    seekTo(video.currentTime + delta);
    setFlash({ kind: delta < 0 ? "back" : "forward", key: Date.now() });
    wake();
  }, [seekTo, wake]);

  const setVol = useCallback((value) => {
    const video = videoRef.current;
    if (!video) return;
    const next = Math.max(0, Math.min(1, value));
    video.volume = next;
    video.muted = next === 0;
  }, []);

  const toggleMute = useCallback(() => {
    const video = videoRef.current;
    if (!video) return;
    if (video.muted || video.volume === 0) {
      video.muted = false;
      if (video.volume === 0) video.volume = 0.6;
    } else {
      video.muted = true;
    }
    wake();
  }, [wake]);

  const toggleFullscreen = useCallback(() => toggleFullscreenRaw(videoRef.current), [toggleFullscreenRaw]);

  // The pass is short-lived. When a piece fails to load (usually an expired
  // pass), fetch a fresh one and carry on from the same moment and quality.
  const recover = useCallback(async () => {
    if (recoveries.current >= MAX_RECOVERIES) {
      setFailure("Playback stopped. Close the video and open it again.");
      return;
    }
    recoveries.current += 1;
    rememberPosition();
    setWaiting(true);
    try {
      await requestPass();
    } catch (err) {
      setFailure(errorMessage(err));
      setWaiting(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [requestPass]);

  // On Auto, two stalls within 15 seconds drop to the next lower quality.
  const noteStall = () => {
    const video = videoRef.current;
    if (choice !== "auto" || seeking.current || !video || video.currentTime < 0.5) return;
    const now = Date.now();
    stalls.current = [...stalls.current.filter((at) => now - at < 15000), now];
    if (stalls.current.length < 2) return;
    stalls.current = [];
    const ascending = [...qualities].sort((a, b) => effectiveHeight(a, sourceHeight) - effectiveHeight(b, sourceHeight));
    const index = ascending.findIndex((quality) => quality.height === autoHeight);
    if (index > 0) {
      rememberPosition();
      setAutoHeight(ascending[index - 1].height);
    }
  };

  const activeLabel = qualities.find((quality) => quality.height === active)?.label || "";
  const preparing = ["pending", "processing"].includes(pass.renditions_status);
  const qualityMenu = {
    selected: choice,
    buttonLabel: activeLabel,
    auto: choice === "auto",
    options: [
      { key: "auto", label: "Auto", sub: choice === "auto" ? activeLabel : "" },
      ...qualities.map((quality) => ({ key: quality.height, label: quality.label, sub: quality.original ? "Original" : "" })),
    ],
    note: preparing ? "Lower qualities are still being prepared. Reopen the video in a few minutes." : "",
    onSelect: chooseQuality,
  };

  const [wx, wy] = WATERMARK_SPOTS[spot];
  const showChrome = chrome || !playing || hold || Boolean(failure);

  return (
    <div
      ref={wrapRef}
      className={`premium-player relative isolate aspect-video w-full select-none overflow-hidden bg-black outline-none ${fullscreen ? "" : "rounded-2xl shadow-[var(--shadow-card)]"} ${showChrome ? "" : "cursor-none"}`}
      tabIndex={0}
      onKeyDown={(event) => handlePlayerKeys(event, {
        toggle,
        seekBy,
        nudgeVolume: (delta) => setVol((videoRef.current?.volume ?? 1) + delta),
        toggleMute,
        toggleFullscreen,
      }) && wake()}
      onMouseMove={wake}
      onMouseLeave={() => playing && !hold && setChrome(false)}
      onTouchStart={wake}
      onContextMenu={(event) => event.preventDefault()}
      onDragStart={(event) => event.preventDefault()}
      data-testid={`premium-player-${asset.id}`}
      aria-label={`${asset.title} video player`}
    >
      {src ? (
        <video
          ref={videoRef}
          className="absolute inset-0 h-full w-full object-contain"
          playsInline
          autoPlay
          preload="metadata"
          controls={false}
          controlsList="nodownload noplaybackrate noremoteplayback"
          disablePictureInPicture
          disableRemotePlayback
          draggable={false}
          onClick={toggle}
          onDoubleClick={toggleFullscreen}
          onPlay={() => {
            setPlaying(true);
            onView();
          }}
          onPause={() => {
            setPlaying(false);
            setChrome(true);
          }}
          onWaiting={() => {
            setWaiting(true);
            noteStall();
          }}
          onSeeking={() => {
            seeking.current = true;
          }}
          onSeeked={() => {
            seeking.current = false;
          }}
          onCanPlay={() => setWaiting(false)}
          onPlaying={() => {
            setWaiting(false);
            recoveries.current = 0;
          }}
          onLoadedMetadata={(event) => {
            const video = event.currentTarget;
            setDuration(video.duration || 0);
            setBuffered(0);
            if (resumeAt.current) {
              const { time, play } = resumeAt.current;
              resumeAt.current = null;
              video.currentTime = time;
              if (play) video.play().catch(() => {});
              else video.pause();
            }
          }}
          onDurationChange={(event) => setDuration(event.currentTarget.duration || 0)}
          onTimeUpdate={(event) => setCurrent(event.currentTarget.currentTime)}
          onProgress={(event) => {
            const video = event.currentTarget;
            const ranges = video.buffered;
            for (let i = 0; i < ranges.length; i += 1) {
              if (ranges.start(i) <= video.currentTime + 0.5) setBuffered(ranges.end(i));
            }
          }}
          onVolumeChange={(event) => {
            setVolume(event.currentTarget.volume);
            setMuted(event.currentTarget.muted);
          }}
          onError={recover}
        />
      ) : null}

      {poster && !duration && !failure ? (
        <div className="no-save pointer-events-none absolute inset-0 z-[1]">{poster}</div>
      ) : null}

      {pass.watermark && !failure ? (
        <span
          className="pointer-events-none absolute z-[2] whitespace-nowrap font-mono text-[11px] font-medium tracking-wide text-white/30 [text-shadow:0_0_3px_rgba(0,0,0,0.45)] transition-[left,top] [transition-duration:2400ms] ease-in-out sm:text-[13px]"
          style={{ left: `${wx}%`, top: `${wy}%` }}
          aria-hidden="true"
        >
          {pass.watermark}
        </span>
      ) : null}

      <div className="pointer-events-none absolute inset-0 z-[3] flex items-center justify-center">
        {waiting && !failure ? <Loader2 className="h-10 w-10 animate-spin text-white/80 drop-shadow" /> : null}
        <AnimatePresence>
          {flash && !waiting ? (
            <motion.span
              key={flash.key}
              initial={{ opacity: 0.9, scale: 0.7 }}
              animate={{ opacity: 0, scale: 1.25 }}
              transition={{ duration: 0.55, ease: EASE_OUT }}
              onAnimationComplete={() => setFlash(null)}
              className="absolute flex h-16 w-16 items-center justify-center rounded-full bg-black/45 text-white backdrop-blur-md"
            >
              {flash.kind === "play" ? <Play className="ml-1 h-7 w-7" /> : null}
              {flash.kind === "pause" ? <Pause className="h-7 w-7" /> : null}
              {flash.kind === "back" ? <RotateCcw className="h-6 w-6" /> : null}
              {flash.kind === "forward" ? <RotateCw className="h-6 w-6" /> : null}
            </motion.span>
          ) : null}
        </AnimatePresence>
      </div>

      <AnimatePresence>
        {!playing && !waiting && !failure && src ? (
          <motion.button
            type="button"
            key="big-play"
            initial={{ opacity: 0, scale: 0.85 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 1.1 }}
            transition={{ duration: 0.3, ease: EASE_OUT }}
            onClick={toggle}
            className="absolute left-1/2 top-1/2 z-[4] flex h-[84px] w-[84px] -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full bg-white/[0.18] text-white shadow-[inset_0_1px_0_rgba(255,255,255,0.45),0_20px_60px_rgba(0,0,0,0.5)] ring-1 ring-white/30 backdrop-blur-2xl backdrop-saturate-150 transition-transform duration-200 hover:scale-[1.06] active:scale-95"
            aria-label="Play"
          >
            <Play className="ml-1 h-9 w-9 fill-current drop-shadow" />
          </motion.button>
        ) : null}
      </AnimatePresence>

      <AnimatePresence>
        {fullscreen && showChrome ? (
          <motion.div
            key="fs-title"
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            transition={{ duration: 0.28, ease: EASE_OUT }}
            className="pointer-events-none absolute inset-x-0 top-0 z-[6] bg-gradient-to-b from-black/70 to-transparent px-6 pb-16 pt-5"
          >
            <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-white/55">Premium</p>
            <p className="mt-0.5 font-display text-[22px] font-semibold tracking-[-0.02em] text-white">{asset.title}</p>
          </motion.div>
        ) : null}
      </AnimatePresence>

      {failure ? (
        <div className="absolute inset-0 z-[5] flex items-center justify-center bg-black/70 p-6 text-center">
          <p className="max-w-sm text-[14px] leading-relaxed text-white/85">{failure}</p>
        </div>
      ) : null}

      <motion.div
        initial={false}
        animate={{ opacity: showChrome ? 1 : 0, y: showChrome ? 0 : 10 }}
        transition={{ duration: 0.28, ease: EASE_OUT }}
        className={`absolute inset-x-0 bottom-0 z-[6] bg-gradient-to-t from-black/85 via-black/40 to-transparent px-3 pb-3 pt-20 sm:px-5 sm:pb-4 ${showChrome ? "" : "pointer-events-none"}`}
      >
        <ControlBar
          playing={playing}
          current={current}
          duration={duration}
          buffered={buffered}
          volume={volume}
          muted={muted}
          fullscreen={fullscreen}
          onToggle={toggle}
          onSeekBy={seekBy}
          onSeekTo={seekTo}
          onVolume={setVol}
          onMute={toggleMute}
          onFullscreen={toggleFullscreen}
          onHold={setHold}
          quality={qualityMenu}
        />
      </motion.div>
    </div>
  );
}

/* ---------- YouTube videos ---------- */

let youTubeApi;
function loadYouTubeApi() {
  if (window.YT?.Player) return Promise.resolve(window.YT);
  if (!youTubeApi) {
    youTubeApi = new Promise((resolve, reject) => {
      const previous = window.onYouTubeIframeAPIReady;
      window.onYouTubeIframeAPIReady = () => {
        previous?.();
        resolve(window.YT);
      };
      const script = document.createElement("script");
      script.src = "https://www.youtube.com/iframe_api";
      script.async = true;
      script.onerror = () => {
        youTubeApi = null;
        reject(new Error("YouTube player failed to load"));
      };
      document.head.appendChild(script);
    });
  }
  return youTubeApi;
}

function YouTubeFramePlayer({ asset, videoId, onView }) {
  const wrapRef = useRef(null);
  const mountRef = useRef(null);
  const playerRef = useRef(null);
  const [ready, setReady] = useState(false);
  const [failure, setFailure] = useState("");
  const [playing, setPlaying] = useState(false);
  const [waiting, setWaiting] = useState(true);
  const [current, setCurrent] = useState(0);
  const [duration, setDuration] = useState(0);
  const [buffered, setBuffered] = useState(0);
  const [volume, setVolume] = useState(1);
  const [muted, setMuted] = useState(false);
  const [fullscreen, toggleFullscreenRaw] = useFullscreen(wrapRef);

  useEffect(() => {
    if (!videoId) {
      setFailure("This YouTube link isn't valid.");
      return undefined;
    }
    let cancelled = false;
    loadYouTubeApi()
      .then((YT) => {
        if (cancelled || !mountRef.current) return;
        playerRef.current = new YT.Player(mountRef.current, {
          videoId,
          host: "https://www.youtube-nocookie.com",
          width: "100%",
          height: "100%",
          playerVars: {
            autoplay: 1,
            controls: 0,
            disablekb: 1,
            fs: 0,
            iv_load_policy: 3,
            playsinline: 1,
            rel: 0,
            origin: window.location.origin,
          },
          events: {
            onReady: (event) => {
              if (cancelled) return;
              setReady(true);
              setDuration(event.target.getDuration() || 0);
              setVolume((event.target.getVolume() ?? 100) / 100);
              setMuted(event.target.isMuted());
              event.target.playVideo();
            },
            onStateChange: (event) => {
              const state = event.data;
              setPlaying(state === 1);
              setWaiting(state === 3 || state === -1);
              if (state === 1) onView();
            },
            onError: () => setFailure("YouTube can't play this video here. It has to be public or unlisted, with embedding allowed."),
          },
        });
      })
      .catch(() => !cancelled && setFailure("The YouTube player couldn't load. Check your connection or ad blocker."));
    return () => {
      cancelled = true;
      try {
        playerRef.current?.destroy?.();
      } catch {
        /* already gone */
      }
      playerRef.current = null;
    };
  }, [videoId, onView]);

  useEffect(() => {
    if (!ready) return undefined;
    const id = setInterval(() => {
      const player = playerRef.current;
      if (!player?.getCurrentTime) return;
      const total = player.getDuration() || 0;
      setCurrent(player.getCurrentTime() || 0);
      setDuration(total);
      setBuffered((player.getVideoLoadedFraction?.() || 0) * total);
    }, 250);
    return () => clearInterval(id);
  }, [ready]);

  const call = (fn) => {
    const player = playerRef.current;
    if (player && ready) fn(player);
  };
  const toggle = () => call((player) => (playing ? player.pauseVideo() : player.playVideo()));
  const seekTo = (time, final = true) => call((player) => {
    player.seekTo(Math.max(0, Math.min(duration, time)), final);
    setCurrent(time);
  });
  const seekBy = (delta) => seekTo(current + delta);
  const setVol = (value) => call((player) => {
    const next = Math.max(0, Math.min(1, value));
    player.setVolume(Math.round(next * 100));
    if (next === 0) player.mute();
    else player.unMute();
    setVolume(next);
    setMuted(next === 0);
  });
  const toggleMute = () => call((player) => {
    if (player.isMuted() || volume === 0) {
      player.unMute();
      if (volume === 0) setVol(0.6);
      setMuted(false);
    } else {
      player.mute();
      setMuted(true);
    }
  });
  const toggleFullscreen = () => toggleFullscreenRaw(null);

  return (
    <div
      ref={wrapRef}
      className={`premium-player flex w-full select-none flex-col overflow-hidden bg-[#0b0b0f] outline-none ${fullscreen ? "h-full" : "rounded-[22px] shadow-[var(--shadow-card)] ring-1 ring-white/10"}`}
      tabIndex={0}
      onKeyDown={(event) => handlePlayerKeys(event, {
        toggle,
        seekBy,
        nudgeVolume: (delta) => setVol(volume + delta),
        toggleMute,
        toggleFullscreen,
      })}
      onContextMenu={(event) => event.preventDefault()}
      data-testid={`premium-player-${asset.id}`}
      aria-label={`${asset.title} video player`}
    >
      <div className={`relative w-full bg-black ${fullscreen ? "min-h-0 flex-1" : "aspect-video"}`}>
        <div ref={mountRef} className="absolute inset-0 h-full w-full" />
        {failure ? (
          <div className="absolute inset-0 flex items-center justify-center bg-black p-6 text-center">
            <p className="max-w-sm text-[14px] leading-relaxed text-white/85">{failure}</p>
          </div>
        ) : !ready ? (
          <div className="absolute inset-0 flex items-center justify-center">
            <Loader2 className="h-10 w-10 animate-spin text-white/80" />
          </div>
        ) : null}
      </div>
      {/* Controls sit under the video: YouTube doesn't allow anything on top of its player. */}
      <div className="relative bg-gradient-to-b from-[#16161c] to-[#0b0b0f] px-3 pb-3.5 pt-3 shadow-[inset_0_1px_0_rgba(255,255,255,0.07)] sm:px-5">
        <ControlBar
          playing={playing}
          current={current}
          duration={duration}
          buffered={buffered}
          volume={muted ? 0 : volume}
          muted={muted}
          fullscreen={fullscreen}
          waiting={waiting && ready && !failure}
          onToggle={toggle}
          onSeekBy={seekBy}
          onSeekTo={seekTo}
          onVolume={setVol}
          onMute={toggleMute}
          onFullscreen={toggleFullscreen}
          onHold={() => {}}
          quality={{
            // No pop-up here: it would cover YouTube's player, which YouTube doesn't allow.
            fixed: true,
            buttonLabel: "Auto · YouTube",
            note: "YouTube picks the quality for its videos automatically, based on the viewer's screen and connection.",
          }}
        />
      </div>
    </div>
  );
}

/* ---------- shared controls ---------- */

function ControlBar({
  playing,
  current,
  duration,
  buffered,
  volume,
  muted,
  fullscreen,
  waiting = false,
  onToggle,
  onSeekBy,
  onSeekTo,
  onVolume,
  onMute,
  onFullscreen,
  onHold,
  quality,
}) {
  const trackRef = useRef(null);
  const [scrub, setScrub] = useState(null);
  const [hover, setHover] = useState(null);
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    onHold?.(scrub !== null || menuOpen);
  }, [scrub, menuOpen, onHold]);

  const ratioFromEvent = (event) => {
    const rect = trackRef.current?.getBoundingClientRect();
    if (!rect || !rect.width) return 0;
    return Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width));
  };

  const onDown = (event) => {
    if (!duration) return;
    event.currentTarget.setPointerCapture?.(event.pointerId);
    const time = ratioFromEvent(event) * duration;
    setScrub(time);
    onSeekTo(time, false);
  };
  const onMove = (event) => {
    setHover(ratioFromEvent(event));
    if (scrub === null) return;
    const time = ratioFromEvent(event) * duration;
    setScrub(time);
    onSeekTo(time, false);
  };
  const onUp = (event) => {
    event.currentTarget.releasePointerCapture?.(event.pointerId);
    if (scrub !== null) onSeekTo(scrub, true);
    setScrub(null);
  };

  const shown = scrub ?? current;
  const progress = duration ? shown / duration : 0;
  const bufferedRatio = duration ? Math.min(1, buffered / duration) : 0;
  const VolumeIcon = muted || volume === 0 ? VolumeX : volume < 0.5 ? Volume1 : Volume2;

  const remaining = Math.max(0, duration - shown);

  return (
    <div className="flex flex-col gap-2.5">
      <div className="flex items-center gap-3">
        <span className="w-11 shrink-0 text-right text-[11.5px] font-semibold tabular-nums text-white/85">{formatTime(shown)}</span>
        <div
          ref={trackRef}
          className="group/track relative flex h-6 flex-1 cursor-pointer touch-none items-center"
          onPointerDown={onDown}
          onPointerMove={onMove}
          onPointerUp={onUp}
          onPointerLeave={() => setHover(null)}
          role="slider"
          aria-label="Seek"
          aria-valuemin={0}
          aria-valuemax={Math.round(duration)}
          aria-valuenow={Math.round(shown)}
          aria-valuetext={`${formatTime(shown)} of ${formatTime(duration)}`}
        >
          <div className={`relative w-full overflow-hidden rounded-full bg-white/[0.14] transition-[height] duration-200 ease-out group-hover/track:h-[8px] ${scrub !== null ? "h-[8px]" : "h-[5px]"}`}>
            <div className="absolute inset-y-0 left-0 rounded-full bg-white/[0.22] transition-[width] duration-300" style={{ width: `${bufferedRatio * 100}%` }} />
            <div
              className="absolute inset-y-0 left-0 rounded-full bg-gradient-to-r from-[rgb(var(--tint)/0.7)] to-[rgb(var(--tint))] shadow-[0_0_14px_rgb(var(--tint)/0.55)]"
              style={{ width: `${progress * 100}%` }}
            />
          </div>
          <span
            className={`pointer-events-none absolute top-1/2 h-4 w-4 -translate-x-1/2 -translate-y-1/2 rounded-full bg-white shadow-[0_0_0_4px_rgb(var(--tint)/0.3),0_2px_8px_rgba(0,0,0,0.5)] transition-transform duration-200 ease-out group-hover/track:scale-100 ${scrub !== null ? "scale-100" : "scale-0"}`}
            style={{ left: `${progress * 100}%` }}
          />
          <AnimatePresence>
            {hover !== null && duration ? (
              <motion.span
                initial={{ opacity: 0, y: 4, scale: 0.92 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: 4, scale: 0.92 }}
                transition={{ duration: 0.16, ease: EASE_OUT }}
                className="pointer-events-none absolute -top-9 -translate-x-1/2 rounded-full bg-white/[0.16] px-2.5 py-1 text-[11.5px] font-semibold tabular-nums text-white shadow-[0_8px_24px_rgba(0,0,0,0.35)] ring-1 ring-white/20 backdrop-blur-xl"
                style={{ left: `${Math.min(96, Math.max(4, hover * 100))}%` }}
              >
                {formatTime(hover * duration)}
              </motion.span>
            ) : null}
          </AnimatePresence>
        </div>
        <span className="w-11 shrink-0 text-[11.5px] font-semibold tabular-nums text-white/45">-{formatTime(remaining)}</span>
      </div>

      <div className="flex items-center gap-2 text-white">
        <button
          type="button"
          onClick={onToggle}
          title={playing ? "Pause (K)" : "Play (K)"}
          aria-label={playing ? "Pause" : "Play"}
          className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-white text-black shadow-[0_6px_20px_rgba(0,0,0,0.35)] transition-transform duration-150 hover:scale-105 active:scale-95"
        >
          {waiting ? (
            <Loader2 className="h-5 w-5 animate-spin" />
          ) : playing ? (
            <Pause className="h-5 w-5 fill-current" />
          ) : (
            <Play className="ml-0.5 h-5 w-5 fill-current" />
          )}
        </button>

        <div className="player-glass flex items-center rounded-full p-0.5">
          <PlayerButton label="Back 10 seconds (J)" onClick={() => onSeekBy(-10)} className="max-sm:hidden">
            <RotateCcw className="h-[17px] w-[17px]" />
          </PlayerButton>
          <PlayerButton label="Forward 10 seconds (L)" onClick={() => onSeekBy(10)} className="max-sm:hidden">
            <RotateCw className="h-[17px] w-[17px]" />
          </PlayerButton>
          <div className="group/vol flex items-center">
            <PlayerButton label={muted ? "Unmute (M)" : "Mute (M)"} onClick={onMute}>
              <VolumeIcon className="h-[18px] w-[18px]" />
            </PlayerButton>
            <input
              type="range"
              min={0}
              max={1}
              step={0.02}
              value={muted ? 0 : volume}
              onChange={(event) => onVolume(Number(event.target.value))}
              style={{ "--vol": `${(muted ? 0 : volume) * 100}%` }}
              className="premium-player-volume w-0 opacity-0 transition-all duration-300 ease-out focus-visible:mr-3 focus-visible:w-20 focus-visible:opacity-100 group-hover/vol:mr-3 group-hover/vol:w-20 group-hover/vol:opacity-100 max-sm:hidden"
              aria-label="Volume"
            />
          </div>
        </div>

        <div className="player-glass ml-auto flex items-center rounded-full p-0.5">
          <QualityMenu quality={quality} open={menuOpen} setOpen={setMenuOpen} />
          <PlayerButton label={fullscreen ? "Exit full screen (F)" : "Full screen (F)"} onClick={onFullscreen}>
            {fullscreen ? <Minimize className="h-[17px] w-[17px]" /> : <Maximize className="h-[17px] w-[17px]" />}
          </PlayerButton>
        </div>
      </div>
    </div>
  );
}

function QualityMenu({ quality, open, setOpen }) {
  if (quality.fixed) {
    return (
      <span
        className="flex h-9 items-center gap-1.5 rounded-full px-3 text-[12px] font-semibold text-white/55"
        title={quality.note}
        data-testid="premium-player-quality"
      >
        <Settings2 className="h-[18px] w-[18px]" />
        {quality.buttonLabel}
      </span>
    );
  }
  return <QualityPopover quality={quality} open={open} setOpen={setOpen} />;
}

function QualityPopover({ quality, open, setOpen }) {
  const ref = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    const close = (event) => {
      if (!ref.current?.contains(event.target)) setOpen(false);
    };
    const onKey = (event) => {
      if (event.key === "Escape") {
        event.stopPropagation();
        setOpen(false);
      }
    };
    document.addEventListener("pointerdown", close, true);
    document.addEventListener("keydown", onKey, true);
    return () => {
      document.removeEventListener("pointerdown", close, true);
      document.removeEventListener("keydown", onKey, true);
    };
  }, [open, setOpen]);

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        className={`flex h-9 items-center gap-1.5 rounded-full px-3 text-[12px] font-semibold text-white/90 transition-[background-color,transform] duration-150 hover:bg-white/[0.14] hover:text-white active:scale-95 ${open ? "bg-white/[0.16]" : ""}`}
        aria-haspopup="menu"
        aria-expanded={open}
        title="Quality"
        data-testid="premium-player-quality"
      >
        <Settings2 className={`h-[18px] w-[18px] transition-transform duration-300 ${open ? "rotate-90" : ""}`} />
        <span className="tabular-nums">
          {quality.auto && quality.buttonLabel !== "Auto" ? <span className="text-white/55">Auto · </span> : null}
          {quality.buttonLabel || "Auto"}
        </span>
      </button>
      <AnimatePresence>
        {open ? (
          <motion.div
            role="menu"
            initial={{ opacity: 0, y: 8, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 6, scale: 0.97 }}
            transition={SPRING_SNAPPY}
            style={{ transformOrigin: "bottom right" }}
            className="absolute bottom-full right-0 z-10 mb-3 w-56 overflow-hidden rounded-[18px] border border-white/15 bg-[#17171d]/80 p-1.5 text-white shadow-[0_24px_60px_rgba(0,0,0,0.55),inset_0_1px_0_rgba(255,255,255,0.12)] backdrop-blur-2xl backdrop-saturate-150"
          >
            <p className="px-2.5 pb-1 pt-1.5 text-[11px] font-semibold uppercase tracking-wide text-white/45">Quality</p>
            {quality.options.map((option) => {
              const selected = option.key === quality.selected;
              return (
                <button
                  key={String(option.key)}
                  type="button"
                  role="menuitemradio"
                  aria-checked={selected}
                  onClick={() => {
                    quality.onSelect(option.key);
                    setOpen(false);
                  }}
                  className={`flex w-full items-center gap-2 rounded-xl px-2.5 py-2 text-left text-[13.5px] transition-colors hover:bg-white/10 ${selected ? "bg-white/[0.08] font-semibold" : "text-white/85"}`}
                >
                  <span className="flex h-4 w-4 items-center justify-center text-[rgb(var(--tint))]">{selected ? <Check className="h-4 w-4" /> : null}</span>
                  <span className="flex-1">{option.label}</span>
                  {option.sub ? <span className="text-[11.5px] text-white/45">{option.sub}</span> : null}
                </button>
              );
            })}
            {quality.note ? (
              <p className="mx-1 mt-1 border-t border-white/10 px-1.5 pb-1 pt-2 text-[11.5px] leading-snug text-white/50">{quality.note}</p>
            ) : null}
          </motion.div>
        ) : null}
      </AnimatePresence>
    </div>
  );
}

function PlayerButton({ label, onClick, children, className = "" }) {
  return (
    <button
      type="button"
      onClick={onClick}
      title={label}
      aria-label={label}
      className={`flex h-9 w-9 items-center justify-center rounded-full text-white/85 transition-[background-color,color,transform] duration-150 hover:bg-white/[0.14] hover:text-white active:scale-90 ${className}`}
    >
      {children}
    </button>
  );
}
