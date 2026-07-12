import {
  AlertCircle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock3,
  ExternalLink,
  Loader2,
  MessageSquare,
  Play,
  Send
} from "lucide-react"
import { useEffect, useMemo, useRef, useState } from "react"

import { api } from "~api/client"
import { createWatchTracker } from "~lib/youtube"
import type { ChatResponse, EvidenceItem, RelatedVideoItem } from "~types"

type SyncState = "idle" | "syncing" | "synced" | "error"
type ChatMessage = {
  id: string
  role: "user" | "assistant"
  content: string
  evidence?: EvidenceItem[]
  followUps?: string[]
}
type RecentChat = {
  id: string
  question: string
  createdAt: string
}

const suggestedPrompts = [
  "Find the video where someone explained network effects.",
  "Summarize everything I watched about AI agents.",
  "How many hours have I spent watching startups?",
  "Which creators discuss venture capital?",
  "Recommend something related to this video."
]

export function Sidebar() {
  const [open, setOpen] = useState(true)
  const [syncState, setSyncState] = useState<SyncState>("idle")

  useEffect(() => {
    return createWatchTracker({
      onEvent: async (event) => {
        setSyncState("syncing")
        try {
          await api.recordWatchEvent(event)
          setSyncState("synced")
        } catch {
          setSyncState("error")
        }
      }
    })
  }, [])

  return (
    <div className="fixed right-3 top-20 z-[2147483647] flex max-h-[calc(100vh-6rem)] items-start gap-2">
      <button
        className="mt-2 grid h-10 w-10 place-items-center rounded-full border border-line bg-paper text-ink shadow-sidebar"
        title={open ? "Collapse YouTube Brain" : "Open YouTube Brain"}
        type="button"
        onClick={() => setOpen((value) => !value)}>
        {open ? <ChevronRight size={18} /> : <ChevronLeft size={18} />}
      </button>

      {open ? (
        <aside className="flex h-[calc(100vh-7rem)] w-[420px] min-w-[340px] flex-col overflow-hidden rounded-lg border border-line bg-paper shadow-sidebar">
          <header className="flex shrink-0 items-center justify-between border-b border-line px-4 py-3">
            <div className="min-w-0">
              <h1 className="truncate text-base font-semibold text-ink">YouTube Brain</h1>
              <p className="text-xs text-[#6a6257]">What do you want to remember?</p>
            </div>
            <SyncPill state={syncState} />
          </header>
          <ChatExperience />
        </aside>
      ) : null}
    </div>
  )
}

function ChatExperience() {
  const [question, setQuestion] = useState("")
  const [messages, setMessages] = useChromeStorage<ChatMessage[]>("chat-messages", [])
  const [recentChats, setRecentChats] = useChromeStorage<RecentChat[]>("recent-chats", [])
  const [loading, setLoading] = useState(false)
  const scrollRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" })
  }, [messages, loading])

  const submit = async (value: string) => {
    const trimmed = value.trim()
    if (!trimmed || loading) return

    const userMessage: ChatMessage = {
      id: crypto.randomUUID(),
      role: "user",
      content: trimmed
    }
    setMessages((current) => [...current, userMessage])
    setRecentChats((current) => [
      { id: crypto.randomUUID(), question: trimmed, createdAt: new Date().toISOString() },
      ...current.filter((item) => item.question !== trimmed)
    ].slice(0, 6))
    setQuestion("")
    setLoading(true)

    try {
      const response = await api.chat(trimmed)
      setMessages((current) => [...current, toAssistantMessage(response)])
    } catch (error) {
      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          content: error instanceof Error ? error.message : "I could not reach YouTube Brain."
        }
      ])
    } finally {
      setLoading(false)
    }
  }

  const hasMessages = messages.length > 0

  return (
    <main className="flex min-h-0 flex-1 flex-col">
      <section ref={scrollRef} className="min-h-0 flex-1 overflow-y-auto px-4 py-4">
        {!hasMessages ? (
          <div className="space-y-5">
            <PromptGrid onSelect={(prompt) => void submit(prompt)} />
            <RecentChats items={recentChats} onSelect={(prompt) => void submit(prompt)} />
          </div>
        ) : (
          <div className="flex flex-col gap-4">
            {messages.map((message) => (
              <MessageBlock key={message.id} message={message} onFollowUp={(prompt) => void submit(prompt)} />
            ))}
            {loading ? <Thinking /> : null}
          </div>
        )}
      </section>

      <form
        className="flex shrink-0 gap-2 border-t border-line bg-[#fbf7ef] p-3"
        onSubmit={(event) => {
          event.preventDefault()
          void submit(question)
        }}>
        <input
          className="min-w-0 flex-1 rounded-md border border-line bg-white px-3 py-2 text-sm text-ink outline-none focus:border-teal"
          value={question}
          placeholder="Ask your watch history"
          onChange={(event) => setQuestion(event.target.value)}
        />
        <button
          className="grid h-10 w-10 shrink-0 place-items-center rounded-md bg-signal text-white disabled:opacity-50"
          title="Send"
          type="submit"
          disabled={loading || !question.trim()}>
          <Send size={17} />
        </button>
      </form>
    </main>
  )
}

function PromptGrid({ onSelect }: { onSelect: (prompt: string) => void }) {
  return (
    <section>
      <h2 className="mb-2 text-xs font-semibold uppercase text-[#6a6257]">Suggested prompts</h2>
      <div className="grid gap-2">
        {suggestedPrompts.map((prompt) => (
          <button
            key={prompt}
            className="rounded-lg border border-line bg-white px-3 py-2 text-left text-sm leading-5 text-ink hover:border-teal"
            type="button"
            onClick={() => onSelect(prompt)}>
            {prompt}
          </button>
        ))}
      </div>
    </section>
  )
}

function RecentChats({ items, onSelect }: { items: RecentChat[]; onSelect: (prompt: string) => void }) {
  if (!items.length) return null
  return (
    <section>
      <h2 className="mb-2 text-xs font-semibold uppercase text-[#6a6257]">Recent chats</h2>
      <div className="grid gap-2">
        {items.map((item) => (
          <button
            key={item.id}
            className="flex items-start gap-2 rounded-lg border border-line bg-white px-3 py-2 text-left hover:border-teal"
            type="button"
            onClick={() => onSelect(item.question)}>
            <MessageSquare className="mt-0.5 shrink-0 text-teal" size={15} />
            <span className="line-clamp-2 text-sm leading-5 text-ink">{item.question}</span>
          </button>
        ))}
      </div>
    </section>
  )
}

function MessageBlock({
  message,
  onFollowUp
}: {
  message: ChatMessage
  onFollowUp: (prompt: string) => void
}) {
  if (message.role === "user") {
    return (
      <div className="ml-auto max-w-[88%] rounded-lg bg-ink px-3 py-2 text-sm leading-5 text-paper">
        {message.content}
      </div>
    )
  }

  return (
    <div className="space-y-3">
      <div className="text-sm leading-6 text-ink">{message.content}</div>
      {message.evidence?.length ? <EvidenceList items={message.evidence} /> : null}
      {message.followUps?.length ? <FollowUps items={message.followUps} onSelect={onFollowUp} /> : null}
    </div>
  )
}

function EvidenceList({ items }: { items: EvidenceItem[] }) {
  return (
    <div className="space-y-2">
      {items.slice(0, 5).map((item) => (
        <EvidenceCard key={item.chunk_id} item={item} />
      ))}
    </div>
  )
}

function EvidenceCard({ item }: { item: EvidenceItem }) {
  const openUrl = item.video_url || `https://www.youtube.com/watch?v=${item.youtube_video_id}`
  return (
    <article className="overflow-hidden rounded-lg border border-line bg-white">
      <div className="flex gap-3 p-3">
        <img
          className="h-20 w-28 shrink-0 rounded-md object-cover"
          src={item.thumbnail_url || `https://i.ytimg.com/vi/${item.youtube_video_id}/hqdefault.jpg`}
          alt=""
        />
        <div className="min-w-0 flex-1">
          <h3 className="line-clamp-2 text-sm font-semibold leading-5 text-ink">{item.title}</h3>
          <p className="mt-1 truncate text-xs text-[#6a6257]">{item.channel_name || "Unknown creator"}</p>
          <div className="mt-2 flex flex-wrap gap-2 text-[11px] text-[#6a6257]">
            <span className="inline-flex items-center gap-1 rounded-full bg-[#f7f2e8] px-2 py-1">
              <Clock3 size={12} />
              {formatTime(item.start_seconds)}
            </span>
            <span className="rounded-full bg-[#edf7f5] px-2 py-1 text-teal">
              {Math.round(item.confidence_score * 100)}% confidence
            </span>
          </div>
        </div>
      </div>
      <div className="border-t border-line px-3 py-2">
        <p className="text-xs leading-5 text-[#332f2a]">{item.match_reason}</p>
        <p className="mt-1 line-clamp-3 text-xs leading-5 text-[#6a6257]">{item.text}</p>
      </div>
      <div className="flex gap-2 border-t border-line p-3">
        <a
          className="inline-flex flex-1 items-center justify-center gap-1 rounded-md border border-line px-2 py-2 text-xs font-medium text-ink hover:border-teal"
          href={openUrl}
          rel="noreferrer">
          <ExternalLink size={14} />
          Open Video
        </a>
        <a
          className="inline-flex flex-1 items-center justify-center gap-1 rounded-md bg-signal px-2 py-2 text-xs font-medium text-white"
          href={item.timestamp_url}
          rel="noreferrer">
          <Play size={14} />
          Jump to Timestamp
        </a>
      </div>
      {item.related_videos.length ? <RelatedVideos items={item.related_videos} /> : null}
    </article>
  )
}

function RelatedVideos({ items }: { items: RelatedVideoItem[] }) {
  return (
    <div className="border-t border-line bg-[#fbf7ef] px-3 py-2">
      <p className="mb-2 text-[11px] font-semibold uppercase text-[#6a6257]">Related watched videos</p>
      <div className="space-y-2">
        {items.slice(0, 3).map((item) => (
          <a key={item.video_id} className="flex gap-2 text-ink" href={item.url} rel="noreferrer">
            <img
              className="h-10 w-16 shrink-0 rounded object-cover"
              src={item.thumbnail_url || `https://i.ytimg.com/vi/${item.youtube_video_id}/mqdefault.jpg`}
              alt=""
            />
            <span className="min-w-0">
              <span className="line-clamp-1 text-xs font-medium">{item.title}</span>
              <span className="line-clamp-1 text-[11px] text-[#6a6257]">{item.reason}</span>
            </span>
          </a>
        ))}
      </div>
    </div>
  )
}

function FollowUps({ items, onSelect }: { items: string[]; onSelect: (prompt: string) => void }) {
  return (
    <div className="flex flex-wrap gap-2">
      {items.slice(0, 3).map((item) => (
        <button
          key={item}
          className="rounded-full border border-line bg-white px-3 py-1.5 text-xs text-ink hover:border-teal"
          type="button"
          onClick={() => onSelect(item)}>
          {item}
        </button>
      ))}
    </div>
  )
}

function Thinking() {
  return (
    <div className="inline-flex items-center gap-2 text-sm text-[#6a6257]">
      <Loader2 className="animate-spin" size={16} />
      Remembering
    </div>
  )
}

function SyncPill({ state }: { state: SyncState }) {
  const config = {
    idle: { label: "Ready", color: "text-[#6a6257]", icon: CheckCircle2 },
    syncing: { label: "Syncing", color: "text-citrus", icon: Loader2 },
    synced: { label: "Synced", color: "text-teal", icon: CheckCircle2 },
    error: { label: "Offline", color: "text-signal", icon: AlertCircle }
  }[state]
  const Icon = config.icon
  return (
    <span className={`inline-flex items-center gap-1 rounded-full bg-white px-2 py-1 text-[11px] ${config.color}`}>
      <Icon className={state === "syncing" ? "animate-spin" : ""} size={13} />
      {config.label}
    </span>
  )
}

function toAssistantMessage(response: ChatResponse): ChatMessage {
  return {
    id: crypto.randomUUID(),
    role: "assistant",
    content: response.answer,
    evidence: response.evidence,
    followUps: response.follow_up_questions
  }
}

function formatTime(seconds: number) {
  const whole = Math.max(Math.floor(seconds), 0)
  const minutes = Math.floor(whole / 60)
  const second = whole % 60
  const hour = Math.floor(minutes / 60)
  const minute = minutes % 60
  if (hour) {
    return `${hour}:${minute.toString().padStart(2, "0")}:${second.toString().padStart(2, "0")}`
  }
  return `${minute}:${second.toString().padStart(2, "0")}`
}

function useChromeStorage<T>(key: string, initialValue: T) {
  const [value, setValue] = useState<T>(initialValue)

  useEffect(() => {
    void chrome.storage.local.get(key, (result) => {
      if (result[key]) setValue(result[key] as T)
    })

    const listener = (changes: { [key: string]: chrome.storage.StorageChange }, area: string) => {
      const change = changes[key]
      if (area === "local" && change) {
        setValue(change.newValue as T)
      }
    }
    chrome.storage.onChanged.addListener(listener)

    return () => chrome.storage.onChanged.removeListener(listener)
  }, [key, initialValue])

  const setStoredValue = useMemo(
    () => (next: T | ((current: T) => T)) => {
      setValue((current) => {
        const resolved = typeof next === "function" ? (next as (current: T) => T)(current) : next
        void chrome.storage.local.set({ [key]: resolved })
        return resolved
      })
    },
    [key]
  )

  return [value, setStoredValue] as const
}
