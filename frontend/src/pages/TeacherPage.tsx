import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
    BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell,
    LineChart, Line, CartesianGrid, Legend,
    PieChart, Pie,
} from 'recharts'
import { api } from '@/api/client'

// ── Types (mirrors backend AnalyticsResponse) ─────────────────────────────────
interface ScoreBucket { range: string; count: number; fill: string }
interface ErrorType { name: string; count: number; color: string }
interface DailyScore { date: string; avg_score: number; submissions: number }
interface StudentRow { student_id: string; username: string; submissions: number; best_score: number; last_score: number; level: string; most_common_error: string }
interface Analytics {
    total_students: number; total_submissions: number
    class_avg_score: number; improvement_rate: number
    score_distribution: ScoreBucket[]
    error_type_distribution: ErrorType[]
    score_trend: DailyScore[]
    top_students: StudentRow[]
    struggling_students: StudentRow[]
    most_common_errors: string[]
}
interface Assignment {
    id: string; title: string; description: string; goal: string
    language: string; max_attempts: number; due_date: string
    student_count: number; avg_score: number; submission_count: number; created_at: string
}

// ── KPI Card ──────────────────────────────────────────────────────────────────
function KpiCard({ icon, label, value, sub, color = 'var(--primary-light)' }: {
    icon: string; label: string; value: string | number; sub?: string; color?: string
}) {
    return (
        <div className="glass-card animate-in" style={{ padding: '18px 20px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 10 }}>
                <span style={{ fontSize: '1.4rem' }}>{icon}</span>
                <span style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', fontWeight: 500 }}>{label}</span>
            </div>
            <div style={{ fontSize: '2rem', fontWeight: 700, color, lineHeight: 1 }}>{value}</div>
            {sub && <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: 4 }}>{sub}</div>}
        </div>
    )
}

// ── Student table row ─────────────────────────────────────────────────────────
function StudentTableRow({ s, rank }: { s: StudentRow; rank: number }) {
    const scoreColor = s.best_score >= 80 ? '#22c55e' : s.best_score >= 60 ? '#eab308' : '#ef4444'
    const trend = s.last_score >= s.best_score - 5 ? '📈' : '📉'
    return (
        <tr style={{ borderBottom: '1px solid rgba(255,255,255,0.05)' }}>
            <td style={{ padding: '8px 12px', color: 'var(--text-muted)', width: 36 }}>#{rank}</td>
            <td style={{ padding: '8px 12px', fontWeight: 600 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <div style={{
                        width: 28, height: 28, borderRadius: '50%',
                        background: `hsl(${(rank * 47) % 360},60%,40%)`,
                        display: 'flex', alignItems: 'center', justifyContent: 'center',
                        fontSize: '0.7rem', fontWeight: 700,
                    }}>
                        {s.username.slice(-2).toUpperCase()}
                    </div>
                    {s.username}
                </div>
            </td>
            <td style={{ padding: '8px 12px' }}>
                <span className={`badge badge-${s.level === 'advanced' ? 'ai' : s.level === 'intermediate' ? 'medium' : 'info'}`}>
                    {s.level === 'advanced' ? '🚀' : s.level === 'intermediate' ? '📚' : '🌱'} {s.level}
                </span>
            </td>
            <td style={{ padding: '8px 12px', textAlign: 'center', color: scoreColor, fontWeight: 700, fontSize: '1.1rem' }}>
                {s.best_score}
            </td>
            <td style={{ padding: '8px 12px', textAlign: 'center', color: 'var(--text-secondary)' }}>
                {trend} {s.last_score}
            </td>
            <td style={{ padding: '8px 12px', textAlign: 'center', color: 'var(--text-muted)' }}>{s.submissions}</td>
            <td style={{ padding: '8px 12px', color: 'var(--text-secondary)', fontSize: '0.8rem' }}>
                <span className="badge badge-high" style={{ fontSize: '0.7rem', padding: '2px 6px' }}>
                    {s.most_common_error}
                </span>
            </td>
        </tr>
    )
}

// ── Custom Pie label ──────────────────────────────────────────────────────────
const renderPieLabel = ({ name, percent }: any) => `${name.split(' ')[0]} ${(percent * 100).toFixed(0)}%`

// ── Assignment Panel ──────────────────────────────────────────────────────────
function AssignmentPanel() {
    const qc = useQueryClient()
    const [showForm, setShowForm] = useState(false)
    const [title, setTitle] = useState('')
    const [goal, setGoal] = useState('')
    const [dueDate, setDueDate] = useState('')

    const { data: assignments = [] } = useQuery<Assignment[]>({
        queryKey: ['assignments'],
        queryFn: () => fetch('/api/v1/teacher/assignments').then(r => r.json()),
    })

    const createMutation = useMutation({
        mutationFn: () => fetch('/api/v1/teacher/assignments', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ title, goal, due_date: dueDate }),
        }).then(r => r.json()),
        onSuccess: () => {
            qc.invalidateQueries({ queryKey: ['assignments'] })
            setShowForm(false); setTitle(''); setGoal('')
        },
    })

    return (
        <div className="glass-card" style={{ padding: 20 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
                <h3 style={{ fontSize: '1rem', fontWeight: 700, margin: 0 }}>📋 Ödevler</h3>
                <button className="btn btn-primary btn-sm" onClick={() => setShowForm(v => !v)}>
                    {showForm ? '✕ Kapat' : '+ Yeni Ödev'}
                </button>
            </div>

            {showForm && (
                <div className="animate-in" style={{
                    marginBottom: 16, display: 'flex', flexDirection: 'column', gap: 10,
                    background: 'rgba(124,58,237,0.06)', border: '1px solid rgba(124,58,237,0.2)', borderRadius: 8, padding: 14
                }}>
                    <input className="input-field" placeholder="Ödev başlığı*" value={title} onChange={e => setTitle(e.target.value)} />
                    <input className="input-field" placeholder="Ödev hedefi (öğrenciye gösterilir)" value={goal} onChange={e => setGoal(e.target.value)} />
                    <input className="input-field" type="date" value={dueDate} onChange={e => setDueDate(e.target.value)} />
                    <button className="btn btn-primary btn-sm" disabled={!title || createMutation.isPending}
                        onClick={() => createMutation.mutate()}>
                        {createMutation.isPending ? '⟳ Oluşturuluyor...' : '✓ Oluştur'}
                    </button>
                </div>
            )}

            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                {assignments.length === 0 ? (
                    <div style={{ color: 'var(--text-muted)', fontSize: '0.875rem', textAlign: 'center', padding: 16 }}>
                        Henüz ödev yok. "+ Yeni Ödev" ile başla.
                    </div>
                ) : (
                    assignments.map(a => (
                        <div key={a.id} className="glass-card" style={{ padding: '10px 14px' }}>
                            <div style={{ fontWeight: 600, fontSize: '0.9rem', marginBottom: 4 }}>{a.title}</div>
                            <div style={{ display: 'flex', gap: 12, fontSize: '0.78rem', color: 'var(--text-secondary)' }}>
                                <span>👥 {a.student_count} öğrenci</span>
                                <span>📊 Ort. {a.avg_score}</span>
                                <span>📝 {a.submission_count} gönderim</span>
                                {a.due_date && <span>📅 {a.due_date}</span>}
                            </div>
                        </div>
                    ))
                )}
            </div>
        </div>
    )
}

// ── Main Teacher Page ─────────────────────────────────────────────────────────
export default function TeacherPage() {
    const [activeTable, setActiveTable] = useState<'top' | 'struggling'>('top')

    const { data: analytics, isLoading, isError } = useQuery<Analytics>({
        queryKey: ['teacher-analytics'],
        queryFn: () => fetch('/api/v1/teacher/analytics').then(r => r.json()),
        staleTime: 30_000,
    })

    if (isLoading) return (
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: 'calc(100vh - var(--header-height))', flexDirection: 'column', gap: 16, color: 'var(--text-muted)' }}>
            <span style={{ fontSize: '2.5rem', animation: 'spin 2s linear infinite', display: 'inline-block' }}>⚙️</span>
            <span>Analitikler yükleniyor...</span>
        </div>
    )

    if (isError || !analytics) return (
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: 'calc(100vh - var(--header-height))', flexDirection: 'column', gap: 12, color: '#fca5a5' }}>
            <span style={{ fontSize: '2.5rem' }}>⚠️</span>
            <span>Backend'e bağlanılamadı. Uvicorn çalışıyor mu?</span>
        </div>
    )

    const chartText = { fill: '#a1a1aa', fontSize: 11 }
    const gridColor = 'rgba(255,255,255,0.05)'

    return (
        <div style={{ overflowY: 'auto', height: 'calc(100vh - var(--header-height))' }}>
            <div style={{ maxWidth: 1400, margin: '0 auto', padding: '24px 20px', display: 'flex', flexDirection: 'column', gap: 24 }}>

                {/* Header */}
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end' }}>
                    <div>
                        <h1 style={{ fontSize: '1.5rem', fontWeight: 700, margin: '0 0 4px' }}>
                            👩‍🏫 <span className="gradient-text">Öğretmen Paneli</span>
                        </h1>
                        <p style={{ color: 'var(--text-secondary)', fontSize: '0.875rem', margin: 0 }}>
                            Sınıf performansı gerçek zamanlı analitik ile izle
                        </p>
                    </div>
                    <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                        Son güncelleme: {new Date().toLocaleTimeString('tr-TR')}
                    </div>
                </div>

                {/* KPI Row */}
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12 }}>
                    <KpiCard icon="👥" label="Toplam Öğrenci" value={analytics.total_students} sub="aktif bu dönem" />
                    <KpiCard icon="📝" label="Toplam Gönderim" value={analytics.total_submissions} sub="tüm ödevler" color="var(--accent)" />
                    <KpiCard icon="📊" label="Sınıf Ortalaması" value={analytics.class_avg_score}
                        sub="100 üzerinden" color={analytics.class_avg_score >= 70 ? '#22c55e' : '#eab308'} />
                    <KpiCard icon="📈" label="Gelişim Oranı" value={`%${analytics.improvement_rate}`}
                        sub="önceki gönderimine göre" color="#06b6d4" />
                </div>

                {/* Most common errors */}
                <div className="glass-card" style={{ padding: '12px 20px', display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
                    <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)', fontWeight: 600 }}>🔥 En Sık Hatalar:</span>
                    {analytics.most_common_errors.map((e, i) => (
                        <span key={i} className="badge badge-high" style={{ fontSize: '0.78rem' }}>#{i + 1} {e}</span>
                    ))}
                </div>

                {/* Charts row */}
                <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: 16 }}>

                    {/* Score Trend LineChart */}
                    <div className="glass-card" style={{ padding: 20 }}>
                        <h3 style={{ fontSize: '0.9rem', fontWeight: 700, marginBottom: 16, color: 'var(--text-secondary)' }}>
                            📈 14 Günlük Skor Trendi
                        </h3>
                        <ResponsiveContainer width="100%" height={200}>
                            <LineChart data={analytics.score_trend} margin={{ right: 8 }}>
                                <CartesianGrid stroke={gridColor} />
                                <XAxis dataKey="date" tick={chartText} />
                                <YAxis domain={[30, 100]} tick={chartText} />
                                <Tooltip
                                    contentStyle={{ background: 'rgba(10,10,26,0.95)', border: '1px solid var(--border)', borderRadius: 8 }}
                                    labelStyle={{ color: 'var(--text-primary)' }}
                                />
                                <Legend wrapperStyle={{ fontSize: 11, color: 'var(--text-secondary)' }} />
                                <Line type="monotone" dataKey="avg_score" name="Ort. Skor" stroke="var(--primary-light)" strokeWidth={2} dot={false} />
                                <Bar dataKey="submissions" name="Gönderim" fill="rgba(6,182,212,0.3)" />
                            </LineChart>
                        </ResponsiveContainer>
                    </div>

                    {/* Error Type PieChart */}
                    <div className="glass-card" style={{ padding: 20 }}>
                        <h3 style={{ fontSize: '0.9rem', fontWeight: 700, marginBottom: 16, color: 'var(--text-secondary)' }}>
                            🍩 Hata Tipi Dağılımı
                        </h3>
                        <ResponsiveContainer width="100%" height={200}>
                            <PieChart>
                                <Pie
                                    data={analytics.error_type_distribution}
                                    dataKey="count"
                                    nameKey="name"
                                    cx="50%" cy="50%"
                                    outerRadius={75}
                                    labelLine={false}
                                    label={renderPieLabel}
                                >
                                    {analytics.error_type_distribution.map((entry, i) => (
                                        <Cell key={i} fill={entry.color} />
                                    ))}
                                </Pie>
                                <Tooltip
                                    contentStyle={{ background: 'rgba(10,10,26,0.95)', border: '1px solid var(--border)', borderRadius: 8 }}
                                />
                            </PieChart>
                        </ResponsiveContainer>
                    </div>
                </div>

                {/* Score Distribution BarChart */}
                <div className="glass-card" style={{ padding: 20 }}>
                    <h3 style={{ fontSize: '0.9rem', fontWeight: 700, marginBottom: 16, color: 'var(--text-secondary)' }}>
                        📊 Skor Dağılımı — Sınıf Histogramı
                    </h3>
                    <ResponsiveContainer width="100%" height={180}>
                        <BarChart data={analytics.score_distribution} margin={{ right: 8 }}>
                            <CartesianGrid stroke={gridColor} vertical={false} />
                            <XAxis dataKey="range" tick={chartText} />
                            <YAxis tick={chartText} allowDecimals={false} />
                            <Tooltip
                                contentStyle={{ background: 'rgba(10,10,26,0.95)', border: '1px solid var(--border)', borderRadius: 8 }}
                                formatter={(v: number) => [`${v} öğrenci`, 'Sayı']}
                            />
                            <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                                {analytics.score_distribution.map((entry, i) => (
                                    <Cell key={i} fill={entry.fill} />
                                ))}
                            </Bar>
                        </BarChart>
                    </ResponsiveContainer>
                </div>

                {/* Bottom row: Student table + Assignment panel */}
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 360px', gap: 16, alignItems: 'start' }}>

                    {/* Student table */}
                    <div className="glass-card" style={{ padding: 0, overflow: 'hidden' }}>
                        <div style={{ padding: '16px 20px', borderBottom: '1px solid var(--border)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                            <h3 style={{ fontSize: '0.9rem', fontWeight: 700, margin: 0 }}>🏆 Öğrenci Listesi</h3>
                            <div className="tab-group" style={{ marginBottom: 0 }}>
                                <button className={`tab ${activeTable === 'top' ? 'active' : ''}`} onClick={() => setActiveTable('top')}>
                                    🥇 En İyi
                                </button>
                                <button className={`tab ${activeTable === 'struggling' ? 'active' : ''}`} onClick={() => setActiveTable('struggling')}>
                                    ⚡ Destek Gerek
                                </button>
                            </div>
                        </div>
                        <div style={{ overflowX: 'auto' }}>
                            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.875rem' }}>
                                <thead>
                                    <tr style={{ borderBottom: '1px solid var(--border)' }}>
                                        {['#', 'Öğrenci', 'Seviye', 'En İyi Skor', 'Son Skor', 'Gönderim', 'En Sık Hata'].map(h => (
                                            <th key={h} style={{ padding: '10px 12px', textAlign: 'left', color: 'var(--text-muted)', fontWeight: 600, fontSize: '0.75rem' }}>
                                                {h}
                                            </th>
                                        ))}
                                    </tr>
                                </thead>
                                <tbody>
                                    {(activeTable === 'top' ? analytics.top_students : analytics.struggling_students)
                                        .map((s, i) => <StudentTableRow key={s.student_id} s={s} rank={i + 1} />)}
                                </tbody>
                            </table>
                        </div>
                    </div>

                    {/* Assignment panel */}
                    <AssignmentPanel />
                </div>

            </div>
        </div>
    )
}
