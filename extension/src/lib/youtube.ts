import type { WatchEventPayload } from "~types"

type WatchTrackerOptions = {
  onEvent: (payload: WatchEventPayload) => Promise<void>
  minEmitSeconds?: number
}

type WatchState = {
  youtubeVideoId: string
  startedAt: Date
  lastEmitAt: number
  lastPosition: number
  accumulatedSeconds: number
  rewatchCount: number
}

export function createWatchTracker({ onEvent, minEmitSeconds = 20 }: WatchTrackerOptions): () => void {
  let state: WatchState | null = null
  let stopped = false

  const tick = async () => {
    if (stopped) {
      return
    }

    const metadata = readVideoMetadata()
    const video = getVideoElement()
    if (!metadata?.youtube_video_id || !video || Number.isNaN(video.duration)) {
      return
    }

    if (!state || state.youtubeVideoId !== metadata.youtube_video_id) {
      state = {
        youtubeVideoId: metadata.youtube_video_id,
        startedAt: new Date(),
        lastEmitAt: 0,
        lastPosition: video.currentTime || 0,
        accumulatedSeconds: 0,
        rewatchCount: 0
      }
    }

    const currentPosition = video.currentTime || 0
    const delta = Math.max(currentPosition - state.lastPosition, 0)
    if (currentPosition + 2 < state.lastPosition) {
      state.rewatchCount += 1
    }
    state.accumulatedSeconds += Math.min(delta, 8)
    state.lastPosition = currentPosition

    const now = Date.now()
    const completionRatio = video.duration ? Math.min(currentPosition / video.duration, 1) : 0
    const shouldEmit =
      now - state.lastEmitAt > minEmitSeconds * 1000 &&
      (state.accumulatedSeconds >= 12 || completionRatio >= 0.25 || video.ended)

    if (!shouldEmit) {
      return
    }

    state.lastEmitAt = now
    await onEvent({
      ...metadata,
      duration_seconds: Math.round(video.duration || metadata.duration_seconds || 0),
      started_at: state.startedAt.toISOString(),
      ended_at: video.ended ? new Date().toISOString() : null,
      last_position_seconds: Math.round(currentPosition),
      duration_watched_seconds: Math.round(state.accumulatedSeconds),
      completion_ratio: completionRatio,
      rewatch_count: state.rewatchCount,
      liked: readLikedState()
    })
  }

  const interval = window.setInterval(() => {
    void tick()
  }, 5000)
  document.addEventListener("yt-navigate-finish", tick)
  void tick()

  return () => {
    stopped = true
    window.clearInterval(interval)
    document.removeEventListener("yt-navigate-finish", tick)
  }
}

export function readVideoMetadata(): Omit<
  WatchEventPayload,
  | "started_at"
  | "ended_at"
  | "last_position_seconds"
  | "duration_watched_seconds"
  | "completion_ratio"
  | "rewatch_count"
  | "liked"
> | null {
  const youtubeVideoId = readVideoId()
  if (!youtubeVideoId) {
    return null
  }
  const title =
    textContent("h1.ytd-watch-metadata yt-formatted-string") ||
    textContent("h1.title") ||
    document.title.replace(" - YouTube", "") ||
    "Untitled video"
  const channelAnchor =
    document.querySelector<HTMLAnchorElement>("ytd-video-owner-renderer a[href*='/@']") ||
    document.querySelector<HTMLAnchorElement>("ytd-channel-name a")
  const channelName = textContent("ytd-video-owner-renderer ytd-channel-name a") || "Unknown Channel"
  const channelUrl = channelAnchor?.href || null
  const handle = channelAnchor?.pathname.startsWith("/@") ? channelAnchor.pathname.slice(1) : null
  const thumbnailUrl = `https://i.ytimg.com/vi/${youtubeVideoId}/hqdefault.jpg`

  return {
    youtube_video_id: youtubeVideoId,
    title,
    url: window.location.href,
    channel: {
      youtube_channel_id: channelAnchor?.pathname || null,
      name: channelName,
      handle,
      url: channelUrl,
      thumbnail_url: null
    },
    description: textContent("#description-inline-expander") || null,
    duration_seconds: Math.round(getVideoElement()?.duration || 0),
    thumbnail_url: thumbnailUrl,
    language: document.documentElement.lang || null
  }
}

function readVideoId(): string | null {
  const url = new URL(window.location.href)
  if (url.pathname === "/watch") {
    return url.searchParams.get("v")
  }
  const shortsMatch = url.pathname.match(/^\/shorts\/([^/?]+)/)
  return shortsMatch?.[1] ?? null
}

function getVideoElement(): HTMLVideoElement | null {
  return document.querySelector("video")
}

function readLikedState(): boolean | null {
  const likeButton = document.querySelector<HTMLButtonElement>(
    "segmented-like-dislike-button-view-model button[aria-pressed], ytd-toggle-button-renderer button[aria-pressed]"
  )
  const pressed = likeButton?.getAttribute("aria-pressed")
  if (pressed === "true") {
    return true
  }
  if (pressed === "false") {
    return false
  }
  return null
}

function textContent(selector: string): string | null {
  const value = document.querySelector(selector)?.textContent?.trim()
  return value ? value.replace(/\s+/g, " ") : null
}
