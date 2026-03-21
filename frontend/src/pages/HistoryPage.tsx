import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api } from '@/api/client'

// ── Types ─────────────────────────────────────────────────────────────────────

interface HistoryItem {
    submission_id: string
    language: string
    status: string
    created_at: string
    score_overall: number
    total_findings: number
}

interface ReportDetail {
    submission_id: string
    language: string
    code: string
    status: string
    created_at: string
    analysis_duration_ms?: number
    report: {
        score_overall: number
        score_maintainability: number
        score_complexity: number
        score_security: number
        score_readability: number
        bugs: { title: string; description: string; line?: number }[]
        code_smells: { title: string; description: string }[]
        security_issues: { title: string; description: string }[]
        ai_summary: string
        total_findings: number
        execution_result?: {
            success: boolean
            output: string
            error: string
            exit_code: number
            duration_ms: number
            timed_out: boolean
            language: string
        }
    } | null
}

// ── Score Ring Mini ───────────────────────────────────────────────────────────

function ScoreBadge({ score }: { score: number }) {
    const color =
        score >= 80 ? '#22c55e' : score >= 60 ? '#eab308' : '#ef4444'
    return (
        <span style={{
            display: 'inline-flex',
            alignItems: 'center',
            justifyContent: 'center',
            width: 44,
            height: 44,
            borderRadius: '50%',
            border: `3px solid ${color}`,
            color,
            fontWeight: 700,
            fontSize: 14,
            background: 'rgba(255,255,255,0.04)',
        }}>
            {score}
        </span>
    )
}

// ── Language Tag ──────────────────────────────────────────────────────────────

function LangTag({ lang }: { lang: string }) {
    const bg = lang === 'javascript' ? '#f7df1e22' : '#3776ab22'
    const color = lang === 'javascript' ? '#f7df1e' : '#3776ab'
    return (
        <span style={{
            display: 'inline-block',
            padding: '2px 10px',
            borderRadius: 12,
            background: bg,
            color,
            fontSize: 12,
            fontWeight: 600,
            border: `1px solid ${color}40`,
        }}>
            {lang === 'javascript' ? '⚡ JS' : '🐍 Python'}
        </span>
    )
}

// ── Status Tag ────────────────────────────────────────────────────────────────

function StatusTag({ status }: { status: string }) {
    const colors: Record<string, string> = {
        completed: '#22c55e',
        failed: '#ef4444',
        pending: '#eab308',
        processing: '#a78bfa',
    }
    const c = colors[status] || '#6b7280'
    return (
        <span style={{
            padding: '2px 10px',
            borderRadius: 12,
            background: `${c}20`,
            color: c,
            fontSize: 11,
            fontWeight: 600,
            border: `1px solid ${c}40`,
            textTransform: 'capitalize',
        }}>
            {status}
        </span>
    )
}

// ── Detail Modal ──────────────────────────────────────────────────────────────

function DetailModal({ submissionId, onClose }: { submissionId: string; onClose: () => void }) {
    const [activeTab, setActiveTab] = useState<'bugs' | 'smells' | 'security' | 'code'>('bugs')

    const { data, isLoading } = useQuery<ReportDetail>({
        queryKey: ['submission', submissionId],
        queryFn: async () => {
            const res = await fetch(`/api/v1/submissions/${submissionId}`)
            if (!res.ok) throw new Error('Not found')
            return res.json()
        },
    })

    return (
        <div style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(0,0,0,0.7)',
            backdropFilter: 'blur(4px)',
            zIndex: 9999,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: 24,
        }} onClick={onClose}>
            <div style={{
                background: 'var(--surface)',
                border: '1px solid var(--border)',
                borderRadius: 16,
                width: '100%',
                maxWidth: 860,
                maxHeight: '90vh',
                overflow: 'hidden',
                display: 'flex',
                flexDirection: 'column',
                boxShadow: '0 32px 64px rgba(0,0,0,0.5)',
            }} onClick={e => e.stopPropagation()}>
                {/* Header */}
                <div style={{
                    padding: '20px 24px',
                    borderBottom: '1px solid var(--border)',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    background: 'rgba(255,255,255,0.02)',
                }}>
                    <div>
                        <div style={{ fontWeight: 700, fontSize: 16 }}>📊 Analiz Raporu</div>
                        <div style={{ color: 'var(--muted)', fontSize: 12, marginTop: 2 }}>
                            #{submissionId.slice(0, 8)}…
                        </div>
                    </div>
                    <button
                        onClick={onClose}
                        style={{
                            background: 'var(--surface-2)',
                            border: '1px solid var(--border)',
                            borderRadius: 8,
                            padding: '6px 14px',
                            color: 'var(--muted)',
                            cursor: 'pointer',
                            fontSize: 14,
                        }}
                    >✕ Kapat</button>
                </div>

                {/* Body */}
                <div style={{ overflow: 'auto', flex: 1, padding: 24 }}>
                    {isLoading && (
                        <div style={{ textAlign: 'center', padding: 48, color: 'var(--muted)' }}>
                            <span className="spin">⟳</span> Yükleniyor…
                        </div>
                    )}
                    {data && (
                        <>
                            {/* Score Overview */}
                            <div style={{
                                display: 'grid',
                                gridTemplateColumns: 'repeat(5, 1fr)',
                                gap: 12,
                                marginBottom: 24,
                            }}>
                                {[
                                    { label: 'Genel', val: data.report?.score_overall ?? 0 },
                                    { label: 'Bakım', val: data.report?.score_maintainability ?? 0 },
                                    { label: 'Karmaş.', val: data.report?.score_complexity ?? 0 },
                                    { label: 'Güvenlik', val: data.report?.score_security ?? 0 },
                                    { label: 'Okunurl.', val: data.report?.score_readability ?? 0 },
                                ].map(({ label, val }) => (
                                    <div key={label} style={{
                                        background: 'var(--surface-2)',
                                        border: '1px solid var(--border)',
                                        borderRadius: 10,
                                        padding: '12px 8px',
                                        textAlign: 'center',
                                    }}>
                                        <ScoreBadge score={val} />
                                        <div style={{ fontSize: 11, color: 'var(--muted)', marginTop: 6 }}>{label}</div>
                                    </div>
                                ))}
                            </div>

                            {/* AI Summary */}
                            {data.report?.ai_summary && (
                                <div style={{
                                    background: 'rgba(139,92,246,0.08)',
                                    border: '1px solid rgba(139,92,246,0.25)',
                                    borderRadius: 10,
                                    padding: '12px 16px',
                                    marginBottom: 20,
                                    fontSize: 14,
                                    lineHeight: 1.6,
                                    color: 'var(--text)',
                                }}>
                                    🤖 <strong>AI Özeti:</strong> {data.report.ai_summary}
                                </div>
                            )}

                            {/* Tabs */}
                            <div style={{ display: 'flex', gap: 4, marginBottom: 16 }}>
                                {([
                                    { id: 'bugs', label: `🐛 Hatalar (${data.report?.bugs?.length ?? 0})` },
                                    { id: 'smells', label: `🦨 Kod Kokusu (${data.report?.code_smells?.length ?? 0})` },
                                    { id: 'security', label: `🛡️ Güvenlik (${data.report?.security_issues?.length ?? 0})` },
                                    { id: 'code', label: '📄 Kod' },
                                ] as const).map(t => (
                                    <button
                                        key={t.id}
                                        onClick={() => setActiveTab(t.id)}
                                        style={{
                                            padding: '6px 14px',
                                            borderRadius: 8,
                                            border: '1px solid var(--border)',
                                            background: activeTab === t.id ? 'var(--primary)' : 'var(--surface-2)',
                                            color: activeTab === t.id ? '#fff' : 'var(--muted)',
                                            cursor: 'pointer',
                                            fontSize: 13,
                                            fontWeight: activeTab === t.id ? 600 : 400,
                                        }}
                                    >
                                        {t.label}
                                    </button>
                                ))}
                            </div>

                            {/* Tab Content */}
                            <FindingList
                                activeTab={activeTab}
                                bugs={data.report?.bugs ?? []}
                                smells={data.report?.code_smells ?? []}
                                security={data.report?.security_issues ?? []}
                                execution={data.report?.execution_result}
                                code={data.code}
                                language={data.language}
                            />
                        </>
                    )}
                </div>
            </div>
        </div>
    )
}

function FindingList({ activeTab, bugs, smells, security, execution, code, language }: {
    activeTab: string
    bugs: { title: string; description: string; line?: number }[]
    smells: { title: string; description: string }[]
    security: { title: string; description: string }[]
    execution?: any
    code: string
    language: string
}) {
    const items =
        activeTab === 'bugs' ? bugs.map(b => ({ ...b, color: '#ef4444', icon: '🐛' })) :
            activeTab === 'smells' ? smells.map(s => ({ ...s, color: '#eab308', icon: '🦨' })) :
                activeTab === 'security' ? security.map(s => ({ ...s, color: '#a78bfa', icon: '🛡️' })) :
                    null

    if (activeTab === 'code') {
        return (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                <pre style={{
                    background: '#0d0d1a',
                    border: '1px solid var(--border)',
                    borderRadius: 10,
                    padding: 16,
                    fontSize: 13,
                    fontFamily: 'JetBrains Mono, Fira Code, monospace',
                    overflowX: 'auto',
                    color: '#e2e8f0',
                    maxHeight: 300,
                    overflowY: 'auto',
                }}>
                    <code>{code}</code>
                </pre>

                {execution && (
                    <div style={{
                        background: '#05050f',
                        border: '1px solid var(--border)',
                        borderRadius: 10,
                        overflow: 'hidden',
                        display: 'flex',
                        flexDirection: 'column'
                    }}>
                        <div style={{ padding: '6px 12px', background: 'rgba(255,255,255,0.03)', borderBottom: '1px solid #ffffff11', fontSize: 11, color: 'var(--muted)', fontWeight: 600 }}>
                            ▶️ TERMINAL ({execution.language?.toUpperCase()})
                        </div>
                        <div style={{ padding: 12, fontSize: 12, fontFamily: 'var(--font-mono)' }}>
                            {execution.output && <div style={{ color: '#a7f3d0', whiteSpace: 'pre-wrap' }}>{execution.output}</div>}
                            {execution.error && (
                                <div style={{ color: '#fca5a5', whiteSpace: 'pre-wrap', marginTop: execution.output ? 8 : 0 }}>
                                    {execution.error}
                                </div>
                            )}
                        </div>
                    </div>
                )}
            </div>
        )
    }

    if (!items || items.length === 0) {
        return (
            <div style={{ textAlign: 'center', padding: 32, color: 'var(--muted)', fontSize: 14 }}>
                ✅ Bu kategoride bulgu yok
            </div>
        )
    }

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            {items.map((item, i) => (
                <div key={i} style={{
                    background: 'var(--surface-2)',
                    border: `1px solid ${item.color}30`,
                    borderLeft: `3px solid ${item.color}`,
                    borderRadius: 8,
                    padding: '10px 14px',
                }}>
                    <div style={{ fontWeight: 600, fontSize: 14, color: item.color }}>
                        {item.icon} {item.title}
                    </div>
                    <div style={{ color: 'var(--muted)', fontSize: 13, marginTop: 4 }}>
                        {item.description}
                    </div>
                </div>
            ))}
        </div>
    )
}

// ── Main Page ─────────────────────────────────────────────────────────────────

export default function HistoryPage() {
    const [selectedId, setSelectedId] = useState<string | null>(null)
    const [filter, setFilter] = useState<'all' | 'python' | 'javascript'>('all')

    const { data, isLoading, isError, refetch } = useQuery<{ items: HistoryItem[]; total: number }>({
        queryKey: ['history'],
        queryFn: async () => {
            const res = await fetch('/api/v1/submissions/history')
            if (!res.ok) throw new Error('Failed to fetch history')
            return res.json()
        },
    })

    const filtered = (data?.items ?? []).filter(
        item => filter === 'all' || item.language === filter
    )

    const formatDate = (iso: string) => {
        const d = new Date(iso)
        return d.toLocaleDateString('tr-TR', {
            day: '2-digit', month: 'short', year: 'numeric',
            hour: '2-digit', minute: '2-digit',
        })
    }

    return (
        <div style={{ padding: '24px 32px', maxWidth: 1100, margin: '0 auto' }}>
            {/* Page Header */}
            <div style={{ marginBottom: 24 }}>
                <h1 style={{ fontSize: 24, fontWeight: 700, marginBottom: 4 }}>
                    📁 Geçmiş Analizler
                </h1>
                <p style={{ color: 'var(--muted)', fontSize: 14 }}>
                    Daha önce analiz ettiğin kodlara geri dön, raporları incele.
                </p>
            </div>

            {/* Filters & Stats */}
            <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginBottom: 20, flexWrap: 'wrap' }}>
                {(['all', 'python', 'javascript'] as const).map(f => (
                    <button
                        key={f}
                        onClick={() => setFilter(f)}
                        style={{
                            padding: '6px 16px',
                            borderRadius: 20,
                            border: '1px solid var(--border)',
                            background: filter === f ? 'var(--primary)' : 'var(--surface-2)',
                            color: filter === f ? '#fff' : 'var(--muted)',
                            cursor: 'pointer',
                            fontSize: 13,
                            fontWeight: filter === f ? 600 : 400,
                            transition: 'all 0.15s',
                        }}
                    >
                        {f === 'all' ? `🗂️ Tümü (${data?.total ?? 0})` : f === 'python' ? '🐍 Python' : '⚡ JavaScript'}
                    </button>
                ))}
                <button
                    onClick={() => refetch()}
                    style={{
                        marginLeft: 'auto',
                        padding: '6px 14px',
                        borderRadius: 20,
                        border: '1px solid var(--border)',
                        background: 'var(--surface-2)',
                        color: 'var(--muted)',
                        cursor: 'pointer',
                        fontSize: 13,
                    }}
                    title="Yenile"
                >
                    🔄 Yenile
                </button>
            </div>

            {/* Content */}
            {isLoading && (
                <div style={{ textAlign: 'center', padding: 80, color: 'var(--muted)' }}>
                    <div style={{ fontSize: 32, marginBottom: 16 }}>⟳</div>
                    <div>Geçmiş analizler yükleniyor…</div>
                </div>
            )}

            {isError && (
                <div style={{
                    textAlign: 'center',
                    padding: 80,
                    color: '#ef4444',
                    background: 'rgba(239,68,68,0.08)',
                    border: '1px solid rgba(239,68,68,0.2)',
                    borderRadius: 12,
                }}>
                    ⚠️ Geçmiş yüklenemedi. Backend çalışıyor mu?
                </div>
            )}

            {!isLoading && !isError && filtered.length === 0 && (
                <div style={{
                    textAlign: 'center',
                    padding: 80,
                    color: 'var(--muted)',
                    border: '1px dashed var(--border)',
                    borderRadius: 12,
                }}>
                    <div style={{ fontSize: 48, marginBottom: 16 }}>📭</div>
                    <div style={{ fontSize: 18, fontWeight: 600, marginBottom: 8 }}>Henüz analiz yok</div>
                    <div style={{ fontSize: 14 }}>
                        {filter !== 'all' ? `${filter} dilinde analiz bulunamadı.` : 'Kod analiz etmeye başla!'}
                    </div>
                </div>
            )}

            {!isLoading && !isError && filtered.length > 0 && (
                <div style={{
                    background: 'var(--surface)',
                    border: '1px solid var(--border)',
                    borderRadius: 12,
                    overflow: 'hidden',
                }}>
                    {/* Table Header */}
                    <div style={{
                        display: 'grid',
                        gridTemplateColumns: '1fr 120px 100px 100px 100px 100px',
                        padding: '10px 20px',
                        fontSize: 11,
                        fontWeight: 700,
                        color: 'var(--muted)',
                        textTransform: 'uppercase',
                        letterSpacing: '0.05em',
                        borderBottom: '1px solid var(--border)',
                        background: 'rgba(255,255,255,0.02)',
                    }}>
                        <span>Tarih</span>
                        <span>Dil</span>
                        <span>Durum</span>
                        <span style={{ textAlign: 'center' }}>Skor</span>
                        <span style={{ textAlign: 'center' }}>Bulgular</span>
                        <span style={{ textAlign: 'center' }}>Detay</span>
                    </div>

                    {/* Rows */}
                    {filtered.map((item, i) => (
                        <div
                            key={item.submission_id}
                            style={{
                                display: 'grid',
                                gridTemplateColumns: '1fr 120px 100px 100px 100px 100px',
                                padding: '14px 20px',
                                alignItems: 'center',
                                borderBottom: i < filtered.length - 1 ? '1px solid var(--border)' : 'none',
                                transition: 'background 0.1s',
                                cursor: 'pointer',
                            }}
                            onMouseEnter={e => (e.currentTarget.style.background = 'rgba(255,255,255,0.03)')}
                            onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}
                            onClick={() => setSelectedId(item.submission_id)}
                        >
                            <div>
                                <div style={{ fontSize: 14, fontWeight: 500 }}>{formatDate(item.created_at)}</div>
                                <div style={{ fontSize: 11, color: 'var(--muted)', marginTop: 2, fontFamily: 'monospace' }}>
                                    #{item.submission_id.slice(0, 8)}
                                </div>
                            </div>
                            <div><LangTag lang={item.language} /></div>
                            <div><StatusTag status={item.status} /></div>
                            <div style={{ textAlign: 'center' }}>
                                <ScoreBadge score={item.score_overall} />
                            </div>
                            <div style={{ textAlign: 'center', color: item.total_findings > 0 ? '#ef4444' : '#22c55e', fontWeight: 700 }}>
                                {item.total_findings}
                            </div>
                            <div style={{ textAlign: 'center' }}>
                                <button
                                    style={{
                                        background: 'rgba(139,92,246,0.15)',
                                        border: '1px solid rgba(139,92,246,0.3)',
                                        borderRadius: 8,
                                        padding: '5px 12px',
                                        color: '#a78bfa',
                                        cursor: 'pointer',
                                        fontSize: 12,
                                        fontWeight: 600,
                                    }}
                                    onClick={e => { e.stopPropagation(); setSelectedId(item.submission_id) }}
                                >
                                    Aç →
                                </button>
                            </div>
                        </div>
                    ))}
                </div>
            )}

            {/* Detail Modal */}
            {selectedId && (
                <DetailModal
                    submissionId={selectedId}
                    onClose={() => setSelectedId(null)}
                />
            )}
        </div>
    )
}
