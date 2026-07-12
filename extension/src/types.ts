export type ChannelPayload = {
  youtube_channel_id?: string | null
  name: string
  handle?: string | null
  url?: string | null
  thumbnail_url?: string | null
}

export type WatchEventPayload = {
  youtube_video_id: string
  title: string
  url: string
  channel: ChannelPayload
  description?: string | null
  duration_seconds?: number | null
  thumbnail_url?: string | null
  language?: string | null
  started_at: string
  ended_at?: string | null
  last_position_seconds: number
  duration_watched_seconds: number
  completion_ratio: number
  rewatch_count: number
  liked?: boolean | null
}

export type EvidenceItem = {
  chunk_id: string
  video_id: string
  youtube_video_id: string
  title: string
  channel_name?: string | null
  thumbnail_url?: string | null
  video_url?: string | null
  text: string
  start_seconds: number
  end_seconds: number
  timestamp_url: string
  confidence_score: number
  match_reason: string
  final_score: number
  semantic_score: number
  lexical_score: number
  keyword_overlap: number
  related_videos: RelatedVideoItem[]
}

export type RelatedVideoItem = {
  video_id: string
  youtube_video_id: string
  title: string
  channel_name?: string | null
  thumbnail_url?: string | null
  url: string
  reason: string
  score: number
}

export type ChatResponse = {
  answer: string
  intent: string
  evidence: EvidenceItem[]
  follow_up_questions: string[]
  latency_ms: number
}

export type SearchResponse = {
  query: string
  results: EvidenceItem[]
  latency_ms: number
}

export type TimelineItem = {
  video_id: string
  youtube_video_id: string
  title: string
  channel_name?: string | null
  watched_at: string
  completion_ratio: number
  url: string
}

export type FacetItem = {
  name: string
  count: number
}

export type RecommendationItem = {
  id: string
  title?: string | null
  category: string
  reason: string
  score: number
  video_id?: string | null
  youtube_video_id?: string | null
  channel_name?: string | null
  thumbnail_url?: string | null
  url?: string | null
  external_video_id?: string | null
  source_video_id?: string | null
  features: Record<string, number>
}

export type StatisticsSummary = {
  videos_watched: number
  watch_sessions: number
  transcript_chunks: number
  channels: number
  top_creators: FacetItem[]
}
