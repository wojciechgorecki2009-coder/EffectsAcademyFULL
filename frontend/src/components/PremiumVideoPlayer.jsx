import { useCallback, useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Loader2, Maximize, Minimize, Pause, Play, RotateCcw, RotateCw, Volume1, Volume2, VolumeX } from "lucide-react";
import { FILE_BASE, api } from "@/lib/api";
import { EASE_OUT } from "@/lib/motion";

/*
 * The site's own player for Premium videos. The file never has a public URL:
 * the API hands out a short-lived pass tied to the signed-in account, the
 * video streams in small pieces, and the viewer's email drifts faintly over
 * the picture so a screen recording can be traced. There is no download
 * control, no picture-in-picture, no cast and no right-click menu.
 */

const MAX_RECOVERIES = 4;
// Corners and edges the watermark drifts between (percent of the frame).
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

export default function PremiumVideoPlayer({ asset, poster = "", onView }) {
  const wrapRef = useRef(null);
  const videoRef = useRef(null);
  const trackRef = useRef(null);
  const hideTimer = useRef(0);
  const viewed = useRef(false);
  const recoveries = useRef(0);
  const resumeAt = useRef(null);

  const [src, setSrc] = useState("");
  const [watermark, setWatermark] = useState("");
  const [failure, setFailure] = useState("");
  const [playing, setPlaying] = useState(false);
  const [waiting, setWaiting] = useState(true);
  const [current, setCurrent] = useState(0);
  const [duration, setDuration] = useState(0);
  const [buffered, setBuffered] = useState(0);
  const [volume, setVolume] = useState(1);
  const [muted, setMuted] = useState(false);
  const [fullscreen, setFullscreen] = useState(false);
  const [chrome, setChrome] = useState(true);
  const [scrubbing, setScrubbing] = useState(false);
  const [hover, setHover] = useState(null);
  const [spot, setSpot] = useState(0);
  const [flash, setFlash] = useState(null);

  const requestPass = useCallback(async () => {
    const { data } = await api.post(`/assets/${asset.id}/stream-token`);
    setWatermark(data.watermark || "");
    setSrc(`${FILE_BASE}${data.url}`);
  }, [asset.id]);

  useEffect(() => {
    let cancelled = false;
    requestPass().catch((err) => {
      if (!cancelled) {
        setFailure(errorMessage(err));
        setWaiting(false);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [requestPass]);

  // The watermark keeps moving so it can't be cropped or blurred out in one place.
  useEffect(() => {
    const id = setInterval(() => setSpot((i) => (i + 1 + Math.floor(Math.random() * 3)) % WATERMARK_SPOTS.length), 7000);
    return () => clearInterval(id);
  }, []);

  useEffect(() => {
    const onChange = () => setFullscreen(document.fullscreenElement === wrapRef.current);
    document.addEventListener("fullscreenchange", onChange);
    return () => document.removeEventListener("fullscreenchange", onChange);
  }, []);

  useEffect(() => () => clearTimeout(hideTimer.current), []);

  const wake = useCallback(() => {
    setChrome(true);
    clearTimeout(hideTimer.current);
    hideTimer.current = setTimeout(() => {
      if (videoRef.current && !videoRef.current.paused) setChrome(false);
    }, 2600);
  }, []);

  const showFlash = (kind) => {
    setFlash({ kind, key: Date.now() });
  };

  const toggle = useCallback(() => {
    const video = videoRef.current;
    if (!video || failure) return;
    if (video.paused) {
      video.play().catch(() => {});
      showFlash("play");
    } else {
      video.pause();
      showFlash("pause");
    }
    wake();
  }, [failure, wake]);

  const seekBy = useCallback((delta) => {
    const video = videoRef.current;
    if (!video || !Number.isFinite(video.duration)) return;
    video.currentTime = Math.max(0, Math.min(video.duration, video.currentTime + delta));
    showFlash(delta < 0 ? "back" : "forward");
    wake();
  }, [wake]);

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

  const toggleFullscreen = useCallback(() => {
    const wrap = wrapRef.current;
    const video = videoRef.current;
    if (!wrap) return;
    if (document.fullscreenElement) {
      document.exitFullscreen?.().catch(() => {});
    } else if (wrap.requestFullscreen) {
      wrap.requestFullscreen().catch(() => {});
    } else if (video?.webkitEnterFullscreen) {
      // iPhone only allows the native fullscreen player.
      video.webkitEnterFullscreen();
    }
  }, []);

  const onKeyDown = (event) => {
    const keys = {
      " ": toggle,
      k: toggle,
      ArrowLeft: () => seekBy(-5),
      ArrowRight: () => seekBy(5),
      j: () => seekBy(-10),
      l: () => seekBy(10),
      ArrowUp: () => setVol((videoRef.current?.volume ?? 1) + 0.1),
      ArrowDown: () => setVol((videoRef.current?.volume ?? 1) - 0.1),
      m: toggleMute,
      f: toggleFullscreen,
    };
    const action = keys[event.key] || keys[event.key?.toLowerCase?.()];
    if (!action) return;
    event.preventDefault();
    event.stopPropagation();
    action();
    wake();
  };

  // The pass is short-lived. When a piece fails to load (usually an expired
  // pass), fetch a fresh one and carry on from the same moment.
  const recover = useCallback(async () => {
    const video = videoRef.current;
    if (recoveries.current >= MAX_RECOVERIES) {
      setFailure("Playback stopped. Close the video and open it again.");
      return;
    }
    recoveries.current += 1;
    resumeAt.current = { time: video?.currentTime || 0, play: video ? !video.paused || playing : false };
    setWaiting(true);
    try {
      await requestPass();
    } catch (err) {
      setFailure(errorMessage(err));
      setWaiting(false);
    }
  }, [playing, requestPass]);

  const ratioFromEvent = (event) => {
    const rect = trackRef.current?.getBoundingClientRect();
    if (!rect || !rect.width) return 0;
    return Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width));
  };

  const scrubTo = (event) => {
    const video = videoRef.current;
    if (!video || !duration) return;
    const time = ratioFromEvent(event) * duration;
    video.currentTime = time;
    setCurrent(time);
  };

  const onTrackDown = (event) => {
    if (!duration) return;
    event.currentTarget.setPointerCapture?.(event.pointerId);
    setScrubbing(true);
    scrubTo(event);
  };
  const onTrackMove = (event) => {
    setHover({ ratio: ratioFromEvent(event) });
    if (scrubbing) scrubTo(event);
  };
  const onTrackUp = (event) => {
    event.currentTarget.releasePointerCapture?.(event.pointerId);
    setScrubbing(false);
  };

  const progress = duration ? current / duration : 0;
  const bufferedRatio = duration ? buffered / duration : 0;
  const VolumeIcon = muted || volume === 0 ? VolumeX : volume < 0.5 ? Volume1 : Volume2;
  const [wx, wy] = WATERMARK_SPOTS[spot];
  const showChrome = chrome || !playing || scrubbing || Boolean(failure);

  return (
    <div
      ref={wrapRef}
      className={`premium-player group/player relative isolate aspect-video w-full select-none overflow-hidden bg-black outline-none ${fullscreen ? "" : "rounded-2xl shadow-[var(--shadow-card)]"} ${showChrome ? "" : "cursor-none"}`}
      tabIndex={0}
      onKeyDown={onKeyDown}
      onMouseMove={wake}
      onMouseLeave={() => playing && setChrome(false)}
      onTouchStart={wake}
      onContextMenu={(event) => event.preventDefault()}
      onDragStart={(event) => event.preventDefault()}
      data-testid={`premium-player-${asset.id}`}
      aria-label={`${asset.title} video player`}
    >
      {src ? (
        <video
          ref={videoRef}
          src={src}
          poster={poster || undefined}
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
            if (!viewed.current) {
              viewed.current = true;
              api.post(`/assets/${asset.id}/view`)
                .then(({ data }) => typeof data?.view_count === "number" && onView?.(data.view_count))
                .catch(() => {});
            }
          }}
          onPause={() => {
            setPlaying(false);
            setChrome(true);
          }}
          onWaiting={() => setWaiting(true)}
          onCanPlay={() => setWaiting(false)}
          onPlaying={() => {
            setWaiting(false);
            recoveries.current = 0;
          }}
          onLoadedMetadata={(event) => {
            const video = event.currentTarget;
            setDuration(video.duration || 0);
            if (resumeAt.current) {
              const { time, play } = resumeAt.current;
              resumeAt.current = null;
              video.currentTime = time;
              if (play) video.play().catch(() => {});
              else video.pause();
            }
          }}
          onDurationChange={(event) => setDuration(event.currentTarget.duration || 0)}
          onTimeUpdate={(event) => {
            if (!scrubbing) setCurrent(event.currentTarget.currentTime);
          }}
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
      ) : poster ? (
        <img src={poster} alt="" className="absolute inset-0 h-full w-full object-contain opacity-60" draggable={false} />
      ) : null}

      {watermark && !failure ? (
        <span
          className="pointer-events-none absolute z-[2] whitespace-nowrap font-mono text-[11px] font-medium tracking-wide text-white/25 mix-blend-screen transition-[left,top] duration-[2400ms] ease-in-out sm:text-[13px]"
          style={{ left: `${wx}%`, top: `${wy}%` }}
          aria-hidden="true"
        >
          {watermark}
        </span>
      ) : null}

      {/* Centre feedback: spinner while loading, a soft pulse on play/pause/seek. */}
      <div className="pointer-events-none absolute inset-0 z-[3] flex items-center justify-center">
        {waiting && !failure ? (
          <Loader2 className="h-10 w-10 animate-spin text-white/80 drop-shadow" />
        ) : null}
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
            className="absolute left-1/2 top-1/2 z-[4] flex h-[72px] w-[72px] -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full border border-white/25 bg-white/15 text-white shadow-[0_12px_40px_rgba(0,0,0,0.45)] backdrop-blur-xl transition-transform hover:scale-105"
            aria-label="Play"
          >
            <Play className="ml-1 h-8 w-8 fill-current" />
          </motion.button>
        ) : null}
      </AnimatePresence>

      {failure ? (
        <div className="absolute inset-0 z-[5] flex items-center justify-center bg-black/70 p-6 text-center">
          <p className="max-w-sm text-[14px] leading-relaxed text-white/85">{failure}</p>
        </div>
      ) : null}

      {/* Controls */}
      <motion.div
        initial={false}
        animate={{ opacity: showChrome ? 1 : 0, y: showChrome ? 0 : 10 }}
        transition={{ duration: 0.28, ease: EASE_OUT }}
        className={`absolute inset-x-0 bottom-0 z-[6] bg-gradient-to-t from-black/75 via-black/30 to-transparent px-3 pb-3 pt-14 sm:px-4 ${showChrome ? "" : "pointer-events-none"}`}
      >
        <div
          ref={trackRef}
          className="group/track relative flex h-5 cursor-pointer items-center touch-none"
          onPointerDown={onTrackDown}
          onPointerMove={onTrackMove}
          onPointerUp={onTrackUp}
          onPointerLeave={() => setHover(null)}
          role="slider"
          aria-label="Seek"
          aria-valuemin={0}
          aria-valuemax={Math.round(duration)}
          aria-valuenow={Math.round(current)}
          aria-valuetext={`${formatTime(current)} of ${formatTime(duration)}`}
        >
          <div className="relative h-[4px] w-full overflow-hidden rounded-full bg-white/20 transition-[height] duration-150 group-hover/track:h-[6px]">
            <div className="absolute inset-y-0 left-0 rounded-full bg-white/30" style={{ width: `${bufferedRatio * 100}%` }} />
            <div className="absolute inset-y-0 left-0 rounded-full bg-white" style={{ width: `${progress * 100}%` }} />
          </div>
          <span
            className="pointer-events-none absolute top-1/2 h-3.5 w-3.5 -translate-x-1/2 -translate-y-1/2 scale-0 rounded-full bg-white shadow-[0_2px_8px_rgba(0,0,0,0.5)] transition-transform duration-150 group-hover/track:scale-100"
            style={{ left: `${progress * 100}%`, ...(scrubbing ? { transform: "translate(-50%, -50%) scale(1)" } : {}) }}
          />
          {hover && duration ? (
            <span
              className="pointer-events-none absolute -top-8 -translate-x-1/2 rounded-md bg-black/70 px-2 py-1 font-mono text-[11px] text-white backdrop-blur"
              style={{ left: `${Math.min(96, Math.max(4, hover.ratio * 100))}%` }}
            >
              {formatTime(hover.ratio * duration)}
            </span>
          ) : null}
        </div>

        <div className="mt-1.5 flex items-center gap-1 text-white sm:gap-2">
          <PlayerButton label={playing ? "Pause (K)" : "Play (K)"} onClick={toggle}>
            {playing ? <Pause className="h-5 w-5 fill-current" /> : <Play className="ml-0.5 h-5 w-5 fill-current" />}
          </PlayerButton>
          <PlayerButton label="Back 10 seconds (J)" onClick={() => seekBy(-10)} className="max-sm:hidden">
            <RotateCcw className="h-[18px] w-[18px]" />
          </PlayerButton>
          <PlayerButton label="Forward 10 seconds (L)" onClick={() => seekBy(10)} className="max-sm:hidden">
            <RotateCw className="h-[18px] w-[18px]" />
          </PlayerButton>

          <div className="group/vol flex items-center">
            <PlayerButton label={muted ? "Unmute (M)" : "Mute (M)"} onClick={toggleMute}>
              <VolumeIcon className="h-5 w-5" />
            </PlayerButton>
            <input
              type="range"
              min={0}
              max={1}
              step={0.02}
              value={muted ? 0 : volume}
              onChange={(event) => setVol(Number(event.target.value))}
              className="premium-player-volume w-0 opacity-0 transition-all duration-200 group-hover/vol:ml-1 group-hover/vol:w-20 group-hover/vol:opacity-100 focus-visible:ml-1 focus-visible:w-20 focus-visible:opacity-100 max-sm:hidden"
              aria-label="Volume"
            />
          </div>

          <span className="ml-1 font-mono text-[12px] tabular-nums text-white/85">
            {formatTime(current)} <span className="text-white/45">/ {formatTime(duration)}</span>
          </span>

          <span className="ml-auto hidden items-center gap-1 rounded-full bg-white/10 px-2.5 py-1 text-[11px] font-medium text-white/70 backdrop-blur sm:inline-flex">
            Premium · watch only
          </span>
          <PlayerButton label={fullscreen ? "Exit full screen (F)" : "Full screen (F)"} onClick={toggleFullscreen} className="max-sm:ml-auto">
            {fullscreen ? <Minimize className="h-[18px] w-[18px]" /> : <Maximize className="h-[18px] w-[18px]" />}
          </PlayerButton>
        </div>
      </motion.div>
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
      className={`flex h-9 w-9 items-center justify-center rounded-full text-white/90 transition-[background-color,transform] duration-150 hover:bg-white/15 hover:text-white active:scale-90 ${className}`}
    >
      {children}
    </button>
  );
}
