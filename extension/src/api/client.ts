import type {
  ChatResponse,
  EvidenceItem,
  FacetItem,
  RecommendationItem,
  SearchResponse,
  StatisticsSummary,
  TimelineItem,
  WatchEventPayload
} from "~types"

const DEFAULT_BASE_URL = "http://localhost:8000"
const DEFAULT_API_KEY = process.env.PLASMO_PUBLIC_YOUTUBE_BRAIN_API_KEY || ""

export class ApiClient {
  constructor(
    private readonly baseUrl = process.env.PLASMO_PUBLIC_YOUTUBE_BRAIN_API_BASE_URL || DEFAULT_BASE_URL,
    private readonly apiKey = DEFAULT_API_KEY
  ) {}

  async recordWatchEvent(payload: WatchEventPayload): Promise<{ video_id: string; queued: boolean }> {
    return this.request("/api/v1/watch-events", {
      method: "POST",
      body: JSON.stringify(payload)
    })
  }

  async chat(question: string): Promise<ChatResponse> {
    return this.request("/api/v1/chat", {
      method: "POST",
      body: JSON.stringify({ question })
    })
  }

  async search(query: string): Promise<SearchResponse> {
    return this.request("/api/v1/search", {
      method: "POST",
      body: JSON.stringify({ query })
    })
  }

  async timeline(): Promise<TimelineItem[]> {
    return this.request("/api/v1/timeline")
  }

  async topics(): Promise<FacetItem[]> {
    return this.request("/api/v1/topics")
  }

  async entities(entityType: "PERSON" | "ORG"): Promise<FacetItem[]> {
    return this.request(`/api/v1/entities/${entityType}`)
  }

  async books(): Promise<FacetItem[]> {
    return this.request("/api/v1/books")
  }

  async statistics(): Promise<StatisticsSummary> {
    return this.request("/api/v1/statistics")
  }

  async recommendations(): Promise<{ items: RecommendationItem[] }> {
    return this.request("/api/v1/recommendations")
  }

  async feedback(chunk: EvidenceItem, feedback: string): Promise<void> {
    await this.request("/api/v1/retrieval-feedback", {
      method: "POST",
      body: JSON.stringify({
        chunk_id: chunk.chunk_id,
        feedback,
        clicked_timestamp_seconds: chunk.start_seconds
      })
    })
  }

  private async request<T>(path: string, init: RequestInit = {}): Promise<T> {
    const headers = new Headers(init.headers)
    if (!headers.has("content-type")) {
      headers.set("content-type", "application/json")
    }
    if (this.apiKey && !headers.has("Authorization")) {
      headers.set("Authorization", `Bearer ${this.apiKey}`)
    }
    const response = await fetch(`${this.baseUrl}${path}`, {
      ...init,
      headers
    })
    if (!response.ok) {
      const message = await response.text()
      throw new Error(message || `Request failed: ${response.status}`)
    }
    return response.json() as Promise<T>
  }
}

export const api = new ApiClient()
