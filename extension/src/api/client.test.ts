import { afterEach, describe, expect, it, vi } from "vitest"

import { ApiClient } from "./client"

describe("ApiClient", () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it("sends watch events to the backend", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ video_id: "video", queued: true }), { status: 200 })
    )
    const client = new ApiClient("http://localhost:8000")

    await client.recordWatchEvent({
      youtube_video_id: "abc123",
      title: "Network effects",
      url: "https://www.youtube.com/watch?v=abc123",
      channel: { name: "Creator" },
      started_at: "2026-07-04T00:00:00.000Z",
      last_position_seconds: 42,
      duration_watched_seconds: 42,
      completion_ratio: 0.5,
      rewatch_count: 0
    })

    expect(fetchMock).toHaveBeenCalledWith(
      "http://localhost:8000/api/v1/watch-events",
      expect.objectContaining({
        method: "POST",
        body: expect.stringContaining("Network effects")
      })
    )
  })

  it("throws a useful error when the backend rejects a request", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("bad request", { status: 400 }))
    const client = new ApiClient("http://localhost:8000")

    await expect(client.search("network effects")).rejects.toThrow("bad request")
  })

  it("sends a bearer token when configured", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ results: [], latency_ms: 1, query: "network effects" }), { status: 200 })
    )
    const client = new ApiClient("http://localhost:8000", "local-token")

    await client.search("network effects")

    const requestInit = fetchMock.mock.calls[0]?.[1] as RequestInit
    expect(new Headers(requestInit.headers).get("Authorization")).toBe("Bearer local-token")
  })
})
