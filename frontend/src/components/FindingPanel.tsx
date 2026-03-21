import { useState } from 'react'
import clsx from 'clsx'
import type { Bug, CodeSmell, SecurityIssue, Suggestion, TestSuggestion, FeedbackReport } from '@/types/api'

// ── Severity Badge ──────────────────────────────────────────────
function SeverityBadge({ severity }: { severity: string }) {
    return <span className={`badge badge-${severity}`}>{severity}</span>
}

// ── Source Badge ────────────────────────────────────────────────
function SourceBadge({ source }: { source: string }) {
    const labels: Record<string, string> = {
        static: '🔧 Static',
        ai: '🧠 AI',
        combined: '⚡ Combined',
    }
    return <span className={`badge badge-${source}`}>{labels[source] ?? source}</span>
}

// ── Bug Card ────────────────────────────────────────────────────
function BugCard({ bug }: { bug: Bug }) {
    const [expanded, setExpanded] = useState(false)

    return (
        <div
            className={clsx('finding-card', bug.severity)}
            onClick={() => setExpanded((v) => !v)}
        >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8 }}>
                <div style={{ flex: 1 }}>
                    <div style={{ display: 'flex', gap: 6, alignItems: 'center', marginBottom: 4, flexWrap: 'wrap' }}>
                        <SeverityBadge severity={bug.severity} />
                        <SourceBadge source={bug.source} />
                        <span style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }}>
                            Satır {bug.location.line}
                        </span>
                    </div>
                    <div style={{ fontWeight: 600, fontSize: '0.9rem', marginBottom: 4 }}>{bug.title}</div>
                    <div style={{ color: 'var(--text-secondary)', fontSize: '0.85rem' }}>{bug.description}</div>
                </div>
                <button
                    className="btn btn-ghost btn-sm"
                    style={{ padding: '4px 8px', fontSize: '1rem' }}
                    onClick={(e) => { e.stopPropagation(); setExpanded((v) => !v) }}
                >
                    {expanded ? '▲' : '▼'}
                </button>
            </div>

            {expanded && (
                <div className="animate-in" style={{ marginTop: 12, display: 'flex', flexDirection: 'column', gap: 10 }}>
                    {bug.educational_explanation && (
                        <div style={{
                            background: 'rgba(124,58,237,0.08)',
                            border: '1px solid rgba(124,58,237,0.2)',
                            borderRadius: 8, padding: 12,
                        }}>
                            <div style={{ fontSize: '0.75rem', color: 'var(--text-accent)', marginBottom: 4, fontWeight: 600 }}>
                                🎓 Neden önemli?
                            </div>
                            <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
                                {bug.educational_explanation}
                            </div>
                        </div>
                    )}
                    {bug.fix_guidance && (
                        <div style={{
                            background: 'rgba(6,182,212,0.06)',
                            border: '1px solid rgba(6,182,212,0.2)',
                            borderRadius: 8, padding: 12,
                        }}>
                            <div style={{ fontSize: '0.75rem', color: 'var(--accent)', marginBottom: 4, fontWeight: 600 }}>
                                🔧 Nasıl düzeltilir?
                            </div>
                            <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>{bug.fix_guidance}</div>
                        </div>
                    )}
                    {bug.learning_connection && (
                        <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)', fontStyle: 'italic' }}>
                            💡 {bug.learning_connection}
                        </div>
                    )}
                    <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', textAlign: 'right' }}>
                        Güven: {Math.round(bug.confidence * 100)}%
                    </div>
                </div>
            )}
        </div>
    )
}

// ── Code Smell Card ─────────────────────────────────────────────
function SmellCard({ smell }: { smell: CodeSmell }) {
    const [expanded, setExpanded] = useState(false)

    return (
        <div className="finding-card" onClick={() => setExpanded((v) => !v)}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                <div style={{ flex: 1 }}>
                    <div style={{ display: 'flex', gap: 6, alignItems: 'center', marginBottom: 4, flexWrap: 'wrap' }}>
                        <span className="badge badge-medium">{smell.smell_type.replace(/_/g, ' ')}</span>
                        <SourceBadge source={smell.source} />
                        <span style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }}>Satır {smell.location.line}</span>
                    </div>
                    <div style={{ fontWeight: 600, fontSize: '0.9rem', marginBottom: 4 }}>{smell.title}</div>
                    <div style={{ color: 'var(--text-secondary)', fontSize: '0.85rem' }}>{smell.description}</div>
                </div>
                <button className="btn btn-ghost btn-sm" style={{ padding: '4px 8px' }}>
                    {expanded ? '▲' : '▼'}
                </button>
            </div>

            {expanded && smell.refactoring_hint && (
                <div className="animate-in" style={{
                    marginTop: 10, background: 'rgba(168,85,247,0.06)',
                    border: '1px solid rgba(168,85,247,0.2)', borderRadius: 8, padding: 10,
                }}>
                    <div style={{ fontSize: '0.75rem', color: '#c4b5fd', marginBottom: 4, fontWeight: 600 }}>
                        ♻️ Refactoring önerisi
                    </div>
                    <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>{smell.refactoring_hint}</div>
                </div>
            )}
        </div>
    )
}

// ── Security Card ───────────────────────────────────────────────
function SecurityCard({ issue }: { issue: SecurityIssue }) {
    const [expanded, setExpanded] = useState(false)

    return (
        <div className={clsx('finding-card', issue.severity)} onClick={() => setExpanded((v) => !v)}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                <div style={{ flex: 1 }}>
                    <div style={{ display: 'flex', gap: 6, alignItems: 'center', marginBottom: 4, flexWrap: 'wrap' }}>
                        <SeverityBadge severity={issue.severity} />
                        <span style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }}>Satır {issue.location.line}</span>
                    </div>
                    <div style={{ fontWeight: 600, fontSize: '0.9rem', marginBottom: 4 }}>🔒 {issue.title}</div>
                    <div style={{ color: 'var(--text-secondary)', fontSize: '0.85rem' }}>{issue.description}</div>
                </div>
                <button className="btn btn-ghost btn-sm" style={{ padding: '4px 8px' }}>{expanded ? '▲' : '▼'}</button>
            </div>

            {expanded && (
                <div className="animate-in" style={{ marginTop: 10, display: 'flex', flexDirection: 'column', gap: 8 }}>
                    {issue.vulnerability_simulation && (
                        <div style={{
                            background: 'rgba(239,68,68,0.06)',
                            border: '1px solid rgba(239,68,68,0.2)',
                            borderRadius: 8, padding: 10,
                        }}>
                            <div style={{ fontSize: '0.75rem', color: '#fca5a5', marginBottom: 4, fontWeight: 600 }}>
                                ⚠️ Güvenlik Simülasyonu
                            </div>
                            <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', fontStyle: 'italic' }}>
                                {issue.vulnerability_simulation}
                            </div>
                        </div>
                    )}
                    {issue.remediation && (
                        <div style={{
                            background: 'rgba(34,197,94,0.06)',
                            border: '1px solid rgba(34,197,94,0.2)',
                            borderRadius: 8, padding: 10,
                        }}>
                            <div style={{ fontSize: '0.75rem', color: '#86efac', marginBottom: 4, fontWeight: 600 }}>
                                ✅ Çözüm
                            </div>
                            <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>{issue.remediation}</div>
                        </div>
                    )}
                </div>
            )}
        </div>
    )
}

// ── Suggestion Card ─────────────────────────────────────────────
function SuggestionCard({ sug }: { sug: Suggestion }) {
    const icons: Record<string, string> = {
        performance: '⚡', readability: '📖', best_practice: '✨', test_coverage: '🧪',
    }
    return (
        <div className="finding-card" style={{ borderLeft: '3px solid var(--accent)' }}>
            <div style={{ display: 'flex', gap: 6, alignItems: 'center', marginBottom: 6, flexWrap: 'wrap' }}>
                <span className="badge badge-info">{icons[sug.category] ?? '💡'} {sug.category.replace(/_/g, ' ')}</span>
            </div>
            <div style={{ fontWeight: 600, fontSize: '0.9rem', marginBottom: 4 }}>{sug.title}</div>
            <div style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', marginBottom: sug.example ? 8 : 0 }}>
                {sug.description}
            </div>
            {sug.example && (
                <pre style={{
                    background: 'rgba(255,255,255,0.03)', border: '1px solid var(--border)',
                    borderRadius: 6, padding: 10, fontSize: '0.8rem',
                    fontFamily: 'var(--font-mono)', color: 'var(--accent-light)',
                    overflowX: 'auto', marginTop: 4,
                }}>{sug.example}</pre>
            )}
        </div>
    )
}

// ── Test Suggestions ────────────────────────────────────────────
function TestSuggestionCard({ test }: { test: TestSuggestion }) {
    return (
        <div className="finding-card" style={{ borderLeft: '3px solid #8b5cf6' }}>
            <div style={{ display: 'flex', gap: 6, alignItems: 'center', marginBottom: 4 }}>
                <span className="badge badge-ai">🧪 {test.edge_case ? 'Edge Case' : 'Unit'}</span>
                <code style={{ fontSize: '0.8rem', color: 'var(--text-accent)' }}>{test.test_name}</code>
            </div>
            <div style={{ color: 'var(--text-secondary)', fontSize: '0.85rem' }}>{test.description}</div>
        </div>
    )
}

// ── Execution Result Card ───────────────────────────────────────
function ExecutionCard({ res }: { res: any }) {
    if (!res) return <EmptyState icon="🚫" message="Kod çalıştırılamadı." />

    return (
        <div className="glass-card animate-in" style={{ padding: 0, overflow: 'hidden', display: 'flex', flexDirection: 'column' }}>
            <div style={{
                padding: '8px 12px', background: 'rgba(255,255,255,0.05)',
                borderBottom: '1px solid var(--border)', display: 'flex', justifyContent: 'space-between', alignItems: 'center'
            }}>
                <div style={{ fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-secondary)' }}>
                    🖥️ {res.language?.toUpperCase()} Terminal
                </div>
                <div style={{ display: 'flex', gap: 4 }}>
                    <span className={`badge ${res.success ? 'badge-low' : 'badge-critical'}`} style={{ fontSize: '0.65rem' }}>
                        {res.success ? 'SUCCESS' : 'EXIT ERROR'}
                    </span>
                    {res.duration_ms > 0 && (
                        <span style={{ fontSize: '0.65rem', color: 'var(--text-muted)' }}>{res.duration_ms}ms</span>
                    )}
                </div>
            </div>

            <div style={{
                padding: 12, background: '#0a0a16', fontFamily: 'var(--font-mono)', fontSize: '0.8rem',
                lineHeight: 1.5, minHeight: 100, maxHeight: 400, overflowY: 'auto'
            }}>
                {res.output && (
                    <div style={{ color: '#a7f3d0', whiteSpace: 'pre-wrap' }}>{res.output}</div>
                )}
                {res.error && (
                    <div style={{ color: '#fca5a5', whiteSpace: 'pre-wrap', marginTop: res.output ? 8 : 0 }}>
                        {res.timed_out ? '⚠️ TIMEOUT: Kod sınırı aştı!' : res.error}
                    </div>
                )}
                {!res.output && !res.error && (
                    <div style={{ color: 'var(--text-muted)', fontStyle: 'italic' }}>[Sessiz çıktı]</div>
                )}
            </div>
        </div>
    )
}


// ── Tab Count Badge ─────────────────────────────────────────────
function Count({ n }: { n: number }) {
    if (n === 0) return null
    return (
        <span style={{
            background: 'rgba(124,58,237,0.25)', color: 'var(--primary-light)',
            padding: '0 6px', borderRadius: 999, fontSize: '0.7rem', fontWeight: 600,
        }}>{n}</span>
    )
}

// ── Main Finding Panel ──────────────────────────────────────────
interface Props {
    report: FeedbackReport
}

type TabId = 'bugs' | 'smells' | 'security' | 'suggestions' | 'tests'

export default function FindingPanel({ report }: Props) {
    const [activeTab, setActiveTab] = useState<TabId>('bugs')

    const tabs: { id: TabId; label: string; count: number }[] = [
        { id: 'bugs', label: '🐛 Bug', count: report.bugs.length },
        { id: 'smells', label: '👃 Smell', count: report.code_smells.length },
        { id: 'security', label: '🔒 Güvenlik', count: report.security_issues.length },
        { id: 'suggestions', label: '💡 Öneri', count: report.suggestions.length },
        { id: 'tests', label: '🧪 Test', count: report.test_suggestions.length },
    ]

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16, height: '100%' }}>
            {/* AI Summary */}
            {report.ai_summary && (
                <div className="glass-card animate-in" style={{ padding: 16 }}>
                    <div style={{ fontSize: '0.75rem', color: 'var(--text-accent)', fontWeight: 600, marginBottom: 6 }}>
                        🧠 AI Analiz Özeti
                    </div>
                    <p style={{ color: 'var(--text-secondary)', fontSize: '0.875rem', lineHeight: 1.7 }}>
                        {report.ai_summary}
                    </p>
                    {report.intent_analysis && (
                        <div style={{ marginTop: 8, paddingTop: 8, borderTop: '1px solid var(--border)' }}>
                            <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginBottom: 4 }}>
                                🎯 Niyet Analizi: {report.intent_analysis}
                            </div>
                            {report.intent_gap && (
                                <div style={{ fontSize: '0.75rem', color: '#fdba74' }}>
                                    ⚡ Boşluk: {report.intent_gap}
                                </div>
                            )}
                        </div>
                    )}
                </div>
            )}

            {/* Stats row */}
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                <div className="glass-card animate-in" style={{ padding: '8px 14px', flex: 1 }}>
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>Toplam</div>
                    <div style={{ fontWeight: 700, fontSize: '1.4rem', color: 'var(--text-primary)' }}>
                        {report.total_findings}
                    </div>
                </div>
                <div className="glass-card animate-in" style={{ padding: '8px 14px', flex: 1 }}>
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>Gösterilen</div>
                    <div style={{ fontWeight: 700, fontSize: '1.4rem', color: 'var(--accent)' }}>
                        {report.visible_findings}
                    </div>
                </div>
                <div className="glass-card animate-in" style={{ padding: '8px 14px', flex: 1 }}>
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>Süre</div>
                    <div style={{ fontWeight: 700, fontSize: '1.2rem', color: 'var(--text-primary)' }}>
                        {(report.analysis_duration_ms / 1000).toFixed(1)}s
                    </div>
                </div>
                {!report.ai_available && (
                    <div className="glass-card animate-in" style={{ padding: '8px 14px', flex: 1 }}>
                        <div style={{ fontSize: '0.7rem', color: '#fca5a5' }}>AI Durumu</div>
                        <div style={{ fontSize: '0.8rem', color: '#f87171' }}>Offline</div>
                    </div>
                )}
            </div>

            {/* Tabs */}
            <div className="tab-group">
                {tabs.map((tab) => (
                    <button
                        key={tab.id}
                        className={`tab ${activeTab === tab.id ? 'active' : ''}`}
                        onClick={() => setActiveTab(tab.id)}
                    >
                        {tab.label} <Count n={tab.count} />
                    </button>
                ))}
            </div>

            {/* Tab content */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10, overflowY: 'auto', flex: 1 }}>
                {activeTab === 'bugs' && (
                    report.bugs.length > 0
                        ? report.bugs.map((b, i) => <BugCard key={b.id || i} bug={b} />)
                        : <EmptyState icon="✅" message="Bug bulunamadı!" />
                )}
                {activeTab === 'smells' && (
                    report.code_smells.length > 0
                        ? report.code_smells.map((s, i) => <SmellCard key={s.id || i} smell={s} />)
                        : <EmptyState icon="✨" message="Code smell bulunamadı!" />
                )}
                {activeTab === 'security' && (
                    report.security_issues.length > 0
                        ? report.security_issues.map((s, i) => <SecurityCard key={s.id || i} issue={s} />)
                        : <EmptyState icon="🔒" message="Güvenlik sorunu bulunamadı!" />
                )}
                {activeTab === 'suggestions' && (
                    report.suggestions.length > 0
                        ? report.suggestions.map((s, i) => <SuggestionCard key={i} sug={s} />)
                        : <EmptyState icon="💡" message="Henüz öneri yok." />
                )}
                {activeTab === 'tests' && (
                    report.test_suggestions.length > 0
                        ? report.test_suggestions.map((t, i) => <TestSuggestionCard key={i} test={t} />)
                        : <EmptyState icon="🧪" message="Test önerisi bulunamadı." />
                )}
            </div>
        </div>
    )
}

function EmptyState({ icon, message }: { icon: string; message: string }) {
    return (
        <div style={{
            display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
            padding: '40px 20px', color: 'var(--text-muted)', gap: 8,
        }}>
            <span style={{ fontSize: '2rem' }}>{icon}</span>
            <span style={{ fontSize: '0.875rem' }}>{message}</span>
        </div>
    )
}
