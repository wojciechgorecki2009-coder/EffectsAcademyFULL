import { useEffect, useRef, useState } from "react";
import { ImageIcon, Loader2 } from "lucide-react";
import { FILE_BASE, api } from "@/lib/api";
import { useAuth } from "@/lib/auth";

/*
 * Shows a Premium asset's thumbnail without putting a usable address in the page.
 *
 * The picture is fetched with the login in a header (never in the address) and
 * shown through a temporary blob address:
 *  - pictures: the address is cancelled as soon as the picture has loaded, so the
 *    one left in the page opens nothing;
 *  - videos: the address is taken off the element once loading starts. Playback carries on.
 *
 * Nobody can stop a visitor saving what their own browser has received. That's why
 * the server decides what to send: people without Premium only ever get the small
 * watermarked copy (see "Premium thumbnails" in backend/server.py).
 */

const isVideoPath = (url = "") => /\.(mp4|webm|mov|m4v)(?:[?#]|$)/i.test(url);

const shortHash = (text) => {
  let hash = 0;
  for (let i = 0; i < text.length; i += 1) hash = (hash * 31 + text.charCodeAt(i)) >>> 0;
  return hash.toString(36);
};

/** Where a Premium thumbnail is read from. Moderators' lists hold the stored file, so it's built here. */
export function premiumMediaPath(asset) {
  const url = asset?.thumbnail_url || "";
  if (!url || url.startsWith("/api/assets/")) return url;
  return `/api/assets/${asset.id}/thumbnail.${isVideoPath(url) ? "mp4" : "img"}?v=${shortHash(url)}`;
}

/** Plays a video from an address that isn't left on the element for anyone to copy. */
export function playWithoutAddress(video, url) {
  // Not before "loadstart": the browser reads the address a moment after it's set.
  // From then on, removing it stops nothing.
  video.addEventListener("loadstart", () => {
    if (video.getAttribute("src") === url) video.removeAttribute("src");
  }, { once: true });
  video.src = url;
}

const block = (event) => event.preventDefault();

export default function ProtectedMedia({ asset, size = "card", className = "", controls = false }) {
  const { hasPremium } = useAuth();
  const base = premiumMediaPath(asset);
  const isVideo = isVideoPath(base);
  const path = base && `${base}&size=${size}`;
  const ref = useRef(null);
  const [near, setNear] = useState(size === "full");
  const [state, setState] = useState("loading");

  // Cards load when they're close to the screen, and videos only play while they're on it.
  useEffect(() => {
    const node = ref.current;
    if (size === "full" || !node) return undefined;
    if (typeof IntersectionObserver === "undefined") {
      setNear(true);
      return undefined;
    }
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) {
        setNear(true);
        node.play?.().catch(() => {});
      } else {
        node.pause?.();
      }
    }, { rootMargin: "300px 0px" });
    observer.observe(node);
    return () => observer.disconnect();
  }, [size, state === "broken"]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!near || !path) return undefined;
    const controller = new AbortController();
    let url = "";
    const release = () => {
      if (url) URL.revokeObjectURL(url);
      url = "";
    };
    setState("loading");
    api.get(path, { baseURL: FILE_BASE, responseType: "blob", signal: controller.signal })
      .then(({ data }) => {
        const node = ref.current;
        if (!node || controller.signal.aborted) return;
        url = URL.createObjectURL(data);
        if (isVideo) {
          node.onloadeddata = () => setState("ready");
          node.onerror = () => setState("broken");
          playWithoutAddress(node, url);
        } else {
          node.onload = () => {
            release();
            setState("ready");
          };
          node.onerror = () => {
            release();
            setState("broken");
          };
          node.src = url;
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) setState("broken");
      });
    return () => {
      controller.abort();
      release();
    };
  }, [near, path, isVideo, hasPremium]); // signing in swaps the watermarked copy for the real one

  const title = asset?.title || "Asset preview";
  if (state === "broken") {
    return (
      <span className={`${className} flex min-h-24 items-center justify-center text-ink-3`} role="img" aria-label={title}>
        <ImageIcon className="h-7 w-7" />
      </span>
    );
  }

  const loading = state === "loading";
  const mediaClass = `${className} transition-opacity duration-300 ${loading ? "opacity-0" : ""}`;
  const media = isVideo ? (
    <video
      ref={ref}
      className={mediaClass}
      muted
      loop
      playsInline
      autoPlay
      controls={controls}
      controlsList="nodownload noremoteplayback"
      disablePictureInPicture
      disableRemotePlayback
      onContextMenu={block}
      aria-label={title}
    />
  ) : (
    <img ref={ref} alt={title} decoding="async" draggable={false} className={mediaClass} />
  );
  if (size !== "full") return media;
  return (
    <div className={`no-save relative ${loading ? "min-h-72" : ""}`} onContextMenu={block} onDragStart={block}>
      {media}
      {loading ? <Loader2 className="absolute inset-0 m-auto h-7 w-7 animate-spin text-ink-3" /> : null}
    </div>
  );
}
