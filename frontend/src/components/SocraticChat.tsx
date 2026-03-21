import { useState, useRef, useEffect } from 'react'
import { useMutation } from '@tanstack/react-query'
import { api } from '@/api/client'
import type { StudentLevel, SocraticResponse } from '@/types/api'

interface Message {
    role: 'user' | 'assistant'
    content: string
}

interface Props {
    code: string
    assignmentGoal?: string
    studentLevel?: StudentLevel
    language: string
}

export default function SocraticChat({ code, assignmentGoal, studentLevel = 'beginner', language }: Props) {
    const [messages, setMessages] = useState<Message[]>([])
    const [input, setInput] = useState('')
    const bottomRef = useRef<HTMLDivElement>(null)

    const mutation = useMutation({
        mutationFn: (question: string) =>
            api.askSocratic({
                code,
                assignment_goal: assignmentGoal,
                student_level: studentLevel,
                student_question: question,
                language: language,
                conversation_history: messages,
            }),
        onSuccess: (data: SocraticResponse) => {
            setMessages((prev) => [
                ...prev,
                { role: 'assistant', content: data.question },
            ])
        },
    })

    const handleSend = () => {
        const q = input.trim()
        if (!q) return
        setMessages((prev) => [...prev, { role: 'user', content: q }])
        setInput('')
        mutation.mutate(q)
    }

    const handleKey = (e: React.KeyboardEvent) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault()
            handleSend()
        }
    }

    useEffect(() => {
        bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
    }, [messages])

    return (
        <div className="glass-card" style={{ display: 'flex', flexDirection: 'column', height: '100%', overflow: 'hidden' }}>
            {/* Header */}
            <div style={{ padding: '14px 16px', borderBottom: '1px solid var(--border)', display: 'flex', alignItems: 'center', gap: 10, flexShrink: 0 }}>
                <div style={{
                    width: 32, height: 32, borderRadius: 8,
                    background: 'linear-gradient(135deg, var(--primary), var(--accent))',
                    display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 16,
                }}>🦉</div>
                <div>
                    <div style={{ fontWeight: 600, fontSize: '0.9rem' }}>Socratic Tutor</div>
                    <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
                        Cevabı söylemez — doğru soruyu sorar
                    </div>
                </div>
            </div>

            {/* Messages */}
            <div style={{ flex: 1, overflowY: 'auto', padding: 16, display: 'flex', flexDirection: 'column', gap: 12 }}>
                {messages.length === 0 ? (
                    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', height: '100%', gap: 12, color: 'var(--text-muted)' }}>
                        <span style={{ fontSize: '2.5rem' }}>🦉</span>
                        <span style={{ fontSize: '0.875rem', textAlign: 'center', maxWidth: 240, lineHeight: 1.6 }}>
                            Kodun hakkında bir soru sor.<br />
                            <strong style={{ color: 'var(--text-accent)' }}>Cevabı değil, yolu bulacağız.</strong>
                        </span>
                        <button
                            className="btn btn-secondary btn-sm"
                            onClick={() => {
                                setInput('Neden kodum çalışmıyor?')
                            }}
                        >
                            Örnek soru: "Neden kodum çalışmıyor?"
                        </button>
                    </div>
                ) : (
                    messages.map((msg, i) => (
                        <div
                            key={i}
                            className="animate-in"
                            style={{ display: 'flex', justifyContent: msg.role === 'user' ? 'flex-end' : 'flex-start' }}
                        >
                            {msg.role === 'assistant' && (
                                <div style={{ width: 28, height: 28, borderRadius: 6, background: 'rgba(124,58,237,0.2)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 14, marginRight: 8, flexShrink: 0, alignSelf: 'flex-end' }}>
                                    🦉
                                </div>
                            )}
                            <div className={`chat-bubble ${msg.role === 'assistant' ? 'chat-bubble-ai' : 'chat-bubble-user'}`}>
                                {msg.content}
                            </div>
                        </div>
                    ))
                )}

                {mutation.isPending && (
                    <div style={{ display: 'flex', justifyContent: 'flex-start', alignItems: 'center', gap: 8 }}>
                        <div style={{ width: 28, height: 28, borderRadius: 6, background: 'rgba(124,58,237,0.2)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 14 }}>🦉</div>
                        <div className="chat-bubble chat-bubble-ai" style={{ display: 'flex', gap: 4, alignItems: 'center' }}>
                            <span>Düşünüyor</span>
                            <span style={{ display: 'inline-flex', gap: 3 }}>
                                {[0, 1, 2].map((i) => (
                                    <span key={i} style={{
                                        width: 5, height: 5, borderRadius: '50%',
                                        background: 'var(--primary-light)',
                                        animation: `pulse-glow 1.2s ${i * 0.2}s ease-in-out infinite`,
                                        display: 'inline-block',
                                    }} />
                                ))}
                            </span>
                        </div>
                    </div>
                )}

                {mutation.isError && (
                    <div style={{ fontSize: '0.8rem', color: '#fca5a5', textAlign: 'center', padding: 8 }}>
                        AI şu an erişilemiyor. Lütfen tekrar dene.
                    </div>
                )}

                <div ref={bottomRef} />
            </div>

            {/* Input */}
            <div style={{ padding: '12px 16px', borderTop: '1px solid var(--border)', display: 'flex', gap: 8, flexShrink: 0 }}>
                <textarea
                    className="input-field"
                    placeholder="Kodun hakkında bir soru sor... (Enter gönderir)"
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    onKeyDown={handleKey}
                    rows={2}
                    style={{ resize: 'none', flex: 1, lineHeight: 1.5 }}
                    disabled={mutation.isPending}
                />
                <button
                    className="btn btn-primary"
                    onClick={handleSend}
                    disabled={mutation.isPending || !input.trim()}
                    style={{ alignSelf: 'flex-end', padding: '10px 16px' }}
                >
                    {mutation.isPending ? '...' : '→'}
                </button>
            </div>
        </div>
    )
}
