import { useEffect, useState } from "react";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectItem,
} from "@/components/ui/select";
import { Upload, ImagePlus, RefreshCw, Clapperboard, ShieldCheck } from "lucide-react";
import { api, buildFileUrl, CATEGORIES, SHOWS } from "@/lib/api";
import { useUploadAccess } from "@/lib/uploadAccess";
import { toast } from "sonner";
import ProtectedMedia from "@/components/ProtectedMedia";

const THUMBNAIL_ACCEPT = "image/*,video/mp4,video/webm,video/quicktime,video/x-m4v";
const PREMIUM_VIDEO_ACCEPT = "video/mp4,video/webm,video/quicktime,video/x-m4v,.mp4,.webm,.mov,.m4v";

const initial = {
  title: "",
  description: "",
  category: "Overlays",
  creator_tag: "",
  ae_version: "",
  bpm: "",
  genre: "",
  show_group: "",
  torrent_type: "Show",
  thumbnail_url: "",
  file_url: "",
  original_filename: "",
  external_url: "",
  is_updated: false,
  updated_at: "",
  is_video: false,
};

const UPDATE_MARKABLE_CATEGORIES = new Set(["Overlays", "Sound FX"]);
const CUSTOM_CREATOR_VALUE = "__new_creator__";

const isVideoPreview = (url = "") => /\.(mp4|webm|mov|m4v)(?:[?#]|$)/i.test(url);

const isDriveUrl = (url = "") =>
  /^https?:\/\/(drive|docs)\.google\.com\/.*(\/d\/|[?&]id=)[\w-]{10,}/i.test(url.trim());

const isYouTubeUrl = (url = "") =>
  /^https?:\/\/(www\.)?(youtube\.com|youtu\.be)\//i.test(url.trim());

const isTypingTarget = (target) => {
  if (!target?.closest) return false;
  return Boolean(target.closest("input, textarea, select, [contenteditable='true'], [role='textbox']"));
};

/* Grabs a frame from a local video file so a Premium video gets a thumbnail
   without the moderator making one. Resolves null when the browser can't
   decode the file (some MOV/HEVC files), and the upload carries on. */
function captureVideoFrame(file) {
  return new Promise((resolve) => {
    const url = URL.createObjectURL(file);
    const video = document.createElement("video");
    let settled = false;
    const finish = (result) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      video.removeAttribute("src");
      video.load();
      URL.revokeObjectURL(url);
      resolve(result);
    };
    const timer = setTimeout(() => finish(null), 10000);
    video.muted = true;
    video.playsInline = true;
    video.preload = "auto";
    video.onerror = () => finish(null);
    video.onloadedmetadata = () => {
      const duration = Number.isFinite(video.duration) ? video.duration : 0;
      video.currentTime = Math.min(2, duration * 0.1);
    };
    video.onseeked = () => {
      try {
        const scale = Math.min(1, 1280 / (video.videoWidth || 1280));
        const canvas = document.createElement("canvas");
        canvas.width = Math.round((video.videoWidth || 1280) * scale);
        canvas.height = Math.round((video.videoHeight || 720) * scale);
        canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);
        canvas.toBlob((blob) => {
          finish(blob ? new File([blob], `${file.name.replace(/\.[^.]+$/, "")}-thumbnail.jpg`, { type: "image/jpeg" }) : null);
        }, "image/jpeg", 0.84);
      } catch {
        finish(null);
      }
    };
    video.src = url;
  });
}

const isVideoFile = (value = "") => /\.(mp4|webm|mov|m4v)(?:[?#]|$)/i.test(value);

async function compressThumbnail(file) {
  if (!file?.type?.startsWith("image/")) return file;
  if (file.type === "image/gif") return file;

  const imageUrl = URL.createObjectURL(file);

  try {
    const img = await new Promise((resolve, reject) => {
      const image = new Image();
      image.onload = () => resolve(image);
      image.onerror = reject;
      image.src = imageUrl;
    });

    const maxWidth = 900;
    const scale = Math.min(1, maxWidth / img.width);
    const width = Math.round(img.width * scale);
    const height = Math.round(img.height * scale);

    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;

    const ctx = canvas.getContext("2d");
    ctx.drawImage(img, 0, 0, width, height);

    const blob = await new Promise((resolve) =>
      canvas.toBlob(resolve, "image/jpeg", 0.82)
    );

    if (!blob) return file;

    return new File(
      [blob],
      file.name.replace(/\.[^.]+$/, "") + "-thumbnail.jpg",
      { type: "image/jpeg" }
    );
  } finally {
    URL.revokeObjectURL(imageUrl);
  }
}

function uploadToPresignedUrl(uploadUrl, file, contentType, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("PUT", uploadUrl);
    xhr.setRequestHeader("Content-Type", contentType || file.type || "application/octet-stream");
    xhr.upload.onprogress = (event) => {
      if (!event.lengthComputable) return;
      onProgress?.(Math.max(1, Math.round((event.loaded / event.total) * 100)));
    };
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) resolve();
      else reject(new Error(`Direct upload failed (${xhr.status})`));
    };
    xhr.onerror = () => reject(new Error("Direct upload failed"));
    xhr.send(file);
  });
}

export default function UploadModal({ open, onOpenChange, editing, onSaved }) {
  const { canDelete } = useUploadAccess();
  const [form, setForm] = useState(editing ? { ...initial, ...editing, genre: editing.genre || editing.bpm || "", bpm: "" } : initial);
  const [uploadingField, setUploadingField] = useState("");
  const [uploadProgress, setUploadProgress] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [knownCreators, setKnownCreators] = useState([]);
  const [knownShows, setKnownShows] = useState([]);
  const [creatorOverrides, setCreatorOverrides] = useState({});

  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));

  const loadDistincts = async () => {
    const [cr, audioAssets, sh, ov] = await Promise.allSettled([
      api.get("/distinct/creators"),
      api.get("/assets", { params: { category: "Audios" } }),
      api.get("/distinct/shows"),
      api.get("/category-overrides", { params: { kind: "creator" } }),
    ]);
    const distinctCreators = cr.status === "fulfilled" ? cr.value.data || [] : [];
    const creatorsFromAudioCategories = audioAssets.status === "fulfilled"
      ? (audioAssets.value.data || []).map((asset) => asset.creator_tag).filter(Boolean)
      : [];
    const grouped = {};
    if (ov.status === "fulfilled") {
      for (const item of ov.value.data || []) grouped[item.name] = item;
    }
    setKnownCreators(Array.from(new Set([...distinctCreators, ...creatorsFromAudioCategories, ...Object.keys(grouped)])));
    setKnownShows(sh.status === "fulfilled" ? sh.value.data || [] : []);
    setCreatorOverrides(grouped);
  };

  useEffect(() => {
    if (open) loadDistincts();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  const setCategory = (v) => {
    setForm((f) => ({ ...f, category: v, ...(v !== "Premium" ? { is_video: false } : {}) }));
  };

  const setPremiumVideo = (on) => {
    setForm((f) => ({
      ...f,
      is_video: on,
      // A watch-only video plays an uploaded video, a Drive video or a YouTube
      // video. Any other link or file can't be played.
      ...(on && !isDriveUrl(f.external_url) && !isYouTubeUrl(f.external_url) ? { external_url: "" } : {}),
      ...(on && f.file_url && !isVideoFile(f.file_url) && !isVideoFile(f.original_filename)
        ? { file_url: "", original_filename: "" }
        : {}),
    }));
  };

  const uploadPremiumVideo = async (file) => {
    const needsThumbnail = !form.thumbnail_url;
    const frame = needsThumbnail ? await captureVideoFrame(file) : null;
    await uploadFile(file, "file_url");
    // The newest choice wins: an uploaded file replaces a pasted link.
    setForm((f) => (f.file_url ? { ...f, external_url: "" } : f));
    if (frame) {
      await uploadFile(frame, "thumbnail_url");
    }
  };

  const uploadViaBackend = async (file, onProgress) => {
    const fd = new FormData();
    fd.append("file", file);
    const { data } = await api.post("/uploads", fd, {
      headers: { "Content-Type": "multipart/form-data" },
      onUploadProgress: (event) => {
        if (!event.total) return;
        onProgress?.(Math.max(1, Math.round((event.loaded / event.total) * 100)));
      },
    });
    return data;
  };

  const uploadAssetFile = async (file, onProgress) => {
    try {
      const { data: presign } = await api.post("/uploads/presign", {
        filename: file.name,
        content_type: file.type || "application/octet-stream",
        size: file.size,
      });
      await uploadToPresignedUrl(
        presign.upload_url,
        file,
        presign.content_type,
        onProgress
      );
      return presign;
    } catch (directError) {
      return uploadViaBackend(file, onProgress);
    }
  };

  const uploadFile = async (file, field) => {
    setUploadingField(field);
    setUploadProgress(0);
    try {
      const data = await uploadAssetFile(file, setUploadProgress);

      setForm((f) => ({
        ...f,
        [field]: data.url,
        ...(field === "file_url" ? { original_filename: data.original_filename || file.name } : {}),
      }));
      setUploadProgress(100);
      toast.success("File uploaded.");
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Upload failed.");
    } finally {
      setUploadingField("");
      setUploadProgress(0);
    }
  };

  const uploadThumbnail = async (file) => {
    const compressed = await compressThumbnail(file);
    await uploadFile(compressed, "thumbnail_url");
  };

  const handleThumbnailPaste = async (e) => {
    const file = Array.from(e.clipboardData?.files || []).find((f) =>
      f.type.startsWith("image/") || f.type.startsWith("video/")
    );

    if (!file) return;

    e.preventDefault();
    await uploadThumbnail(file);
  };

  const submit = async (e) => {
    e.preventDefault();
    if (!form.title.trim()) return toast.error("Title is required.");
    if (form.category === "Videos" && !isYouTubeUrl(form.external_url))
      return toast.error("Videos need a valid YouTube link.");
    if (
      isPremiumVideo &&
      !isDriveUrl(form.external_url) &&
      !isYouTubeUrl(form.external_url) &&
      !(isVideoFile(form.file_url) || isVideoFile(form.original_filename))
    )
      return toast.error("Upload a video, or paste a Google Drive or YouTube link.");
    if (!form.file_url && !form.external_url)
      return toast.error("Provide a file upload or external link.");
    setSubmitting(true);
    try {
      const payload = {
        ...form,
        file_url: form.category === "Videos" ? "" : form.file_url,
        original_filename: form.category === "Videos" ? "" : form.original_filename,
        is_video: isPremiumVideo,
        external_url: isPremiumVideo
          ? (isDriveUrl(form.external_url) || isYouTubeUrl(form.external_url) ? form.external_url.trim() : "")
          : form.external_url,
        bpm: "",
        genre: form.genre || form.bpm || "",
        ...(editing?.id && !canMarkUpdated ? { is_updated: false, updated_at: "" } : {}),
      };
      if (editing?.id) {
        await api.patch(`/assets/${editing.id}`, payload);
        toast.success("Asset updated.");
      } else {
        await api.post("/assets", payload);
        toast.success("Asset published.");
      }
      onSaved?.();
      onOpenChange(false);
      setForm(initial);
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Could not save.");
    }
    setSubmitting(false);
  };

  const isAudio = form.category === "Audios";
  const isVideo = form.category === "Videos";
  const isPF = form.category === "Project Files";
  const isTorrent = form.category === "Torrents";
  const isPremiumCategory = form.category === "Premium";
  const isPremiumVideo = isPremiumCategory && Boolean(form.is_video);
  const categoryOptions = canDelete ? CATEGORIES : CATEGORIES.filter((c) => c !== "Premium");
  const canMarkUpdated = Boolean(editing?.id) && UPDATE_MARKABLE_CATEGORIES.has(form.category);
  const creatorSuggestions = Array.from(
    new Set([...knownCreators, ...Object.keys(creatorOverrides)].filter(Boolean))
  )
    .filter((name) => !creatorOverrides[name]?.deleted)
    .sort((a, b) => a.localeCompare(b));
  const creatorSelectValue =
    form.creator_tag && creatorSuggestions.includes(form.creator_tag)
      ? form.creator_tag
      : CUSTOM_CREATOR_VALUE;
  const showCustomCreatorInput = creatorSelectValue === CUSTOM_CREATOR_VALUE;
  const thumbnailPreviewSrc = buildFileUrl(form.thumbnail_url);
  // A saved Premium thumbnail only opens for a signed-in member or moderator. A new one isn't locked yet.
  const savedPremiumThumbnail = editing?.category === "Premium" && Boolean(form.thumbnail_url) && form.thumbnail_url === editing.thumbnail_url;

  const uploadLabel = (field, ready) => {
    if (uploadingField !== field) return ready ? "File ready ✓" : "Click to upload";
    return uploadProgress ? `Uploading ${uploadProgress}%...` : "Preparing upload...";
  };

  return (
    <Dialog
      open={open}
      onOpenChange={(v) => {
        onOpenChange(v);
        if (v) {
          loadDistincts();
        }
      }}
    >
      <DialogContent
        className="glass border-[var(--line)] text-ink max-w-2xl max-h-[92vh] overflow-y-auto"
        data-testid="upload-modal"
      >
        <DialogHeader>
          <DialogTitle className="font-display text-2xl">
            {editing ? "Edit Asset" : "Upload Asset"}
          </DialogTitle>
          <DialogDescription className="text-ink-2">
            {isVideo
              ? "Paste a YouTube link and it will play directly inside the Videos tab."
              : isPremiumVideo
                ? "Upload a video or link one from Google Drive or YouTube. Premium members watch it in the site's own player and can't download it."
                : "Pick a category, drop a thumbnail, and add one file or external link."}
          </DialogDescription>
        </DialogHeader>

        <form
          onSubmit={submit}
          onKeyDownCapture={(event) => {
            if ((event.key === " " || event.code === "Space") && isTypingTarget(event.target)) {
              event.stopPropagation();
            }
          }}
          className="space-y-4"
        >
          <div className="grid grid-cols-2 gap-3">
            <div className="col-span-2">
              <label className="text-xs font-semibold text-ink-3">
                Title
              </label>
              <Input
                value={form.title}
                onChange={(e) => set("title", e.target.value)}
                placeholder={isVideo ? "Video title" : "Asset title"}
                className="bg-[var(--fill)] border-[var(--line)] mt-1"
                data-testid="upload-title-input"
              />
            </div>

            <div className="col-span-2">
              <label className="text-xs font-semibold text-ink-3">
                Category
              </label>
              <Select value={form.category} onValueChange={setCategory}>
                <SelectTrigger
                  className="bg-[var(--fill)] border-[var(--line)] mt-1"
                  data-testid="upload-category-select"
                >
                  <SelectValue />
                </SelectTrigger>
                <SelectContent className="glass border-[var(--line)] text-ink">
                  {categoryOptions.map((c) => (
                    <SelectItem key={c} value={c}>
                      {c}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            {isPremiumCategory && (
              <label
                className={`col-span-2 group flex cursor-pointer items-start gap-3 rounded-xl border px-4 py-3 transition-colors ${isPremiumVideo ? "border-[#ffd66b]/35 bg-[#ffd66b]/[0.08]" : "border-[var(--line)] bg-[var(--fill)] hover:bg-[var(--fill-2)]"}`}
                data-testid="upload-premium-video-toggle"
              >
                <span className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-md border transition-all ${isPremiumVideo ? "border-[#ffe49a] bg-[#ffd66b] text-black shadow-[0_0_18px_rgba(255,214,107,0.3)]" : "border-[var(--line-strong)] bg-[var(--fill)] text-transparent"}`}>
                  <Clapperboard className="h-3.5 w-3.5" />
                </span>
                <input
                  type="checkbox"
                  checked={isPremiumVideo}
                  onChange={(e) => setPremiumVideo(e.target.checked)}
                  className="sr-only"
                  data-testid="upload-premium-video-checkbox"
                />
                <span>
                  <span className="block text-sm font-semibold text-ink">
                    This is a Premium video
                  </span>
                  <span className="mt-1 block text-xs text-ink-2">
                    Premium members watch it in the site's own player, with a quality menu and no download button. Upload the video or link it from Google Drive or YouTube. Uploaded and Drive videos stream in small pieces with a short-lived pass, and each viewer's email is shown faintly over the picture.
                  </span>
                </span>
              </label>
            )}

            {canMarkUpdated && (
              <label className="col-span-2 group cursor-pointer rounded-xl border border-amber-300/20 bg-amber-300/5 px-4 py-3 flex items-start gap-3 hover:bg-amber-300/10 transition-colors">
                <span className={`mt-0.5 w-5 h-5 rounded-md border flex items-center justify-center transition-all ${form.is_updated ? "bg-amber-300 border-amber-200 text-black shadow-[0_0_18px_rgba(251,191,36,0.25)]" : "border-[var(--line-strong)] bg-[var(--fill)] text-transparent"}`}>
                  <RefreshCw className="w-3.5 h-3.5" />
                </span>
                <input
                  type="checkbox"
                  checked={Boolean(form.is_updated)}
                  onChange={(e) => setForm((f) => ({
                    ...f,
                    is_updated: e.target.checked,
                    updated_at: e.target.checked ? f.updated_at : "",
                  }))}
                  className="sr-only"
                  data-testid="upload-updated-checkbox"
                />
                <span>
                  <span className="block text-sm font-semibold text-amber-100">
                    Mark this asset as updated
                  </span>
                  <span className="block text-xs text-ink-2 mt-1">
                    Use this when the existing Drive link now contains a new overlay or sound effect. It will move back into Recently Added and show an UPDATED tag.
                  </span>
                </span>
              </label>
            )}

            <div className="col-span-2">
              <label className="text-xs font-semibold text-ink-3">
                Description
              </label>
              <Textarea
                value={form.description}
                onChange={(e) => set("description", e.target.value)}
                rows={3}
                className="bg-[var(--fill)] border-[var(--line)] mt-1 resize-none"
                data-testid="upload-description-input"
              />
            </div>

            {isAudio && (
              <>
                <div>
                  <label className="text-xs font-semibold text-ink-3">
                    Creator
                  </label>
                  <Select
                    value={creatorSelectValue}
                    onValueChange={(value) => {
                      set("creator_tag", value === CUSTOM_CREATOR_VALUE ? "" : value);
                    }}
                  >
                    <SelectTrigger
                      className="bg-[var(--fill)] border-[var(--line)] mt-1"
                      data-testid="upload-creator-select"
                    >
                      <SelectValue placeholder="Choose a creator" />
                    </SelectTrigger>
                    <SelectContent className="glass border-[var(--line)] text-ink">
                      {creatorSuggestions.map((creator) => (
                        <SelectItem key={creator} value={creator}>
                          {creator}
                        </SelectItem>
                      ))}
                      <SelectItem value={CUSTOM_CREATOR_VALUE}>
                        New creator / type one
                      </SelectItem>
                    </SelectContent>
                  </Select>
                  {showCustomCreatorInput && (
                    <Input
                      value={form.creator_tag}
                      onChange={(e) => set("creator_tag", e.target.value)}
                      placeholder="Type a new creator name"
                      className="bg-[var(--fill)] border-[var(--line)] mt-2"
                      data-testid="upload-creator-input"
                    />
                  )}
                </div>
                <div>
                  <label className="text-xs font-semibold text-ink-3">
                    Genre
                  </label>
                  <Input
                    value={form.genre || form.bpm || ""}
                    onChange={(e) => set("genre", e.target.value)}
                    placeholder="e.g. phonk, cinematic, dark"
                    className="bg-[var(--fill)] border-[var(--line)] mt-1"
                    data-testid="upload-genre-input"
                  />
                </div>
              </>
            )}

            {!isAudio && (
              <div className="col-span-2">
                <label className="text-xs font-semibold text-ink-3">
                  Creator Tag
                </label>
                <Input
                  value={form.creator_tag}
                  onChange={(e) => set("creator_tag", e.target.value)}
                  placeholder="e.g. mrbit_100"
                  className="bg-[var(--fill)] border-[var(--line)] mt-1"
                />
              </div>
            )}

            {isPF && (
              <div>
                <label className="text-xs font-semibold text-ink-3">
                  AE Version
                </label>
                <Input
                  value={form.ae_version}
                  onChange={(e) => set("ae_version", e.target.value)}
                  placeholder="e.g. After Effects 2024"
                  className="bg-[var(--fill)] border-[var(--line)] mt-1"
                />
              </div>
            )}

            {isTorrent && (
              <>
                <div>
                  <label className="text-xs font-semibold text-ink-3">
                    Type
                  </label>
                  <Select
                    value={form.torrent_type || "Show"}
                    onValueChange={(v) => set("torrent_type", v)}
                  >
                    <SelectTrigger className="bg-[var(--fill)] border-[var(--line)] mt-1" data-testid="upload-torrent-type">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent className="glass border-[var(--line)] text-ink">
                      <SelectItem value="Show">Show</SelectItem>
                      <SelectItem value="Movie">Movie</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                {form.torrent_type !== "Movie" && (
                  <div>
                    <label className="text-xs font-semibold text-ink-3">
                      Show (type to add a new one)
                    </label>
                    <Input
                      list="show-suggestions"
                      value={form.show_group}
                      onChange={(e) => set("show_group", e.target.value)}
                      placeholder="e.g. The Boys or your own"
                      className="bg-[var(--fill)] border-[var(--line)] mt-1"
                      data-testid="upload-show-input"
                    />
                    <datalist id="show-suggestions">
                      {[
                        ...SHOWS,
                        ...knownShows.filter((s) => !SHOWS.includes(s)),
                      ].map((s) => (
                        <option key={s} value={s} />
                      ))}
                    </datalist>
                  </div>
                )}
              </>
            )}

            <div className="col-span-2" onPaste={handleThumbnailPaste}>
              <label className="text-xs font-semibold text-ink-3">
                Thumbnail / Preview URL
              </label>
              <div className="flex gap-2 mt-1">
                <Input
                  value={form.thumbnail_url}
                  onChange={(e) => set("thumbnail_url", e.target.value)}
                  placeholder="https://... or upload image, GIF, MP4"
                  className="bg-[var(--fill)] border-[var(--line)]"
                  data-testid="upload-thumbnail-url"
                />
                <label className="cursor-pointer bg-[var(--fill)] border border-[var(--line)] px-3 rounded-md flex items-center hover:bg-[var(--fill-2)] btn-press">
                  <ImagePlus className="w-4 h-4" />
                  <input
                    type="file"
                    accept={THUMBNAIL_ACCEPT}
                    hidden
                    onChange={(e) =>
                      e.target.files?.[0] &&
                      uploadThumbnail(e.target.files[0])
                    }
                  />
                </label>
              </div>
              {uploadingField === "thumbnail_url" && (
                <p className="mt-1 text-xs text-ink-2">
                  {uploadProgress ? `Uploading preview ${uploadProgress}%...` : "Preparing preview upload..."}
                </p>
              )}
              <p className="mt-1 text-xs text-ink-3">
                Supports JPG/PNG, animated GIF, and MP4/WebM previews. Snipping Tool paste still works for images.
              </p>
              {thumbnailPreviewSrc && (
                savedPremiumThumbnail ? (
                  <ProtectedMedia asset={editing} className="mt-2 max-h-44 w-full rounded-lg border border-[var(--line)] object-cover" />
                ) : isVideoPreview(thumbnailPreviewSrc) ? (
                  <video
                    src={thumbnailPreviewSrc}
                    className="mt-2 w-full max-h-44 object-cover rounded-lg border border-[var(--line)] bg-[var(--fill)]"
                    muted
                    loop
                    playsInline
                    autoPlay
                    controls
                  />
                ) : (
                  <img
                    src={thumbnailPreviewSrc}
                    alt=""
                    className="mt-2 w-full max-h-44 object-cover rounded-lg border border-[var(--line)]"
                  />
                )
              )}
            </div>

            <div className={`col-span-2 grid ${isVideo || isPremiumVideo ? "grid-cols-1" : "grid-cols-2"} gap-3 mt-2 pt-3 border-t border-[var(--line)]`}>
              {!isVideo && (
              <div>
                <label className="text-xs font-semibold text-ink-3">
                  {isPremiumVideo ? "Video file (MP4 / WebM / MOV)" : "File Upload (≤ 50MB)"}
                </label>
                <label className={`mt-1 flex items-center justify-center gap-2 cursor-pointer bg-[var(--fill)] border border-dashed border-[var(--line)] rounded-md hover:bg-[var(--fill-2)] btn-press text-sm text-ink-2 ${isPremiumVideo ? "h-16" : "h-11"}`}>
                  {isPremiumVideo ? <Clapperboard className="w-4 h-4" /> : <Upload className="w-4 h-4" />}
                  {isPremiumVideo && uploadingField !== "file_url" && !form.file_url
                    ? "Click to upload the video"
                    : uploadLabel("file_url", Boolean(form.file_url))}
                  <input
                    type="file"
                    hidden
                    accept={isPremiumVideo ? PREMIUM_VIDEO_ACCEPT : undefined}
                    data-testid="upload-file-input"
                    onChange={(e) => {
                      const file = e.target.files?.[0];
                      e.target.value = "";
                      if (!file) return;
                      if (isPremiumVideo) uploadPremiumVideo(file);
                      else uploadFile(file, "file_url");
                    }}
                  />
                </label>
                {isPremiumVideo && (
                  <p className="mt-1.5 flex items-start gap-1.5 text-xs text-ink-3">
                    <ShieldCheck className="mt-px h-3.5 w-3.5 shrink-0" />
                    <span>
                      {form.original_filename ? `${form.original_filename} · ` : ""}
                      If there's no thumbnail yet, a frame from the video is used. H.264 MP4 plays in every browser.
                    </span>
                  </p>
                )}
              </div>
              )}
              {isPremiumVideo && (
                <div>
                  <div className="flex items-center gap-3 text-[11px] font-semibold uppercase tracking-wide text-ink-3">
                    <span className="h-px flex-1 bg-[var(--line)]" /> or link it <span className="h-px flex-1 bg-[var(--line)]" />
                  </div>
                  <label className="mt-2 block text-xs font-semibold text-ink-3">
                    Google Drive or YouTube link
                  </label>
                  <Input
                    value={form.external_url}
                    onChange={(e) => {
                      const value = e.target.value;
                      // A pasted link replaces an uploaded file.
                      setForm((f) => ({
                        ...f,
                        external_url: value,
                        ...(value.trim() && f.file_url ? { file_url: "", original_filename: "" } : {}),
                      }));
                    }}
                    placeholder="https://drive.google.com/file/d/... or https://youtu.be/..."
                    className="bg-[var(--fill)] border-[var(--line)] mt-1"
                    data-testid="upload-video-link"
                  />
                  <p className={`mt-1.5 text-xs leading-relaxed ${isYouTubeUrl(form.external_url) ? "rounded-lg border border-amber-300/25 bg-amber-300/[0.07] px-2.5 py-2 text-amber-100/90" : "text-ink-3"}`}>
                    {isDriveUrl(form.external_url)
                      ? "Drive: share the file as \"Anyone with the link\". It's copied into Effects Academy's storage after you publish, so members never see the Drive link. Lower qualities are made automatically."
                      : isYouTubeUrl(form.external_url)
                        ? "Not leak-proof: YouTube videos play through YouTube's own embed, which shows YouTube's title and logo, and anyone can find the YouTube link in the page. For a video that must stay private, download it from YouTube Studio and upload the file, or use Google Drive."
                        : form.external_url.trim()
                          ? "That isn't a Google Drive file link or a YouTube link."
                          : "Drive videos are copied into the site's storage. YouTube videos play from YouTube."}
                  </p>
                </div>
              )}
              {!isPremiumVideo && (
              <div>
                <label className="text-xs font-semibold text-ink-3">
                  {isVideo ? "YouTube URL" : "External URL (Drive / Mega)"}
                </label>
                <Input
                  value={form.external_url}
                  onChange={(e) => set("external_url", e.target.value)}
                  placeholder={isVideo ? "https://www.youtube.com/watch?v=..." : "https://drive.google.com/..."}
                  className="bg-[var(--fill)] border-[var(--line)] mt-1"
                  data-testid="upload-external-url"
                />
                {isVideo && (
                  <p className="mt-1 text-xs text-ink-3">
                    YouTube, youtu.be, Shorts, and embed links are supported.
                  </p>
                )}
              </div>
              )}
            </div>
          </div>

          <Button
            type="submit"
            disabled={submitting || Boolean(uploadingField)}
            className="w-full bg-neon text-[#05050A] hover:bg-neon/90 font-semibold btn-press h-11"
            data-testid="upload-submit-btn"
          >
            {submitting ? "Saving..." : editing ? "Save Changes" : "Publish Asset"}
          </Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}
