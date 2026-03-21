import { useEffect, useState, useRef } from 'react'

// ── Types ─────────────────────────────────────────────────────────────────────
interface BadgeInfo {
    id: string
    name: string
    description: string
    icon: string
    color: string
    xp_reward: number
    rarity: 'common' | 'rare' | 'epic' | 'legendary'
}

interface LevelInfo {
    level: number
    title: string
    icon: string
    current_xp: number
    xp_for_next: number
    progress_pct: number
}

interface GamificationResult {
    xp_earned: number
    total_xp: number
    level_info: LevelInfo
    newly_unlocked_badges: BadgeInfo[]
    leveled_up: boolean
    submission_count: number
}

// ── Rarity colours ────────────────────────────────────────────────────────────
const RARITY_COLORS = {
    common: { bg: 'rgba(99,102,241,0.15)', border: '#6366f1', glow: '0 0 12px rgba(99,102,241,0.4)' },
    rare: { bg: 'rgba(139,92,246,0.15)', border: '#8b5cf6', glow: '0 0 16px rgba(139,92,246,0.5)' },
    epic: { bg: 'rgba(249,115,22,0.15)', border: '#f97316', glow: '0 0 20px rgba(249,115,22,0.6)' },
    legendary: { bg: 'rgba(245,158,11,0.15)', border: '#f59e0b', glow: '0 0 28px rgba(245,158,11,0.8)' },
}

// ── Single badge card (popup) ─────────────────────────────────────────────────
function BadgeCard({ badge, index }: { badge: BadgeInfo; index: number }) {
    const [visible, setVisible] = useState(false)
    const colors = RARITY_COLORS[badge.rarity]

    useEffect(() => {
        const t = setTimeout(() => setVisible(true), index * 300)
        return () => clearTimeout(t)
    }, [index])

    return (
        <div style={{
            transform: visible ? 'translateY(0) scale(1)' : 'translateY(20px) scale(0.8)',
            opacity: visible ? 1 : 0,
            transition: 'all 0.5s cubic-bezier(0.34, 1.56, 0.64, 1)',
            background: colors.bg,
            border: `1px solid ${colors.border}`,
            boxShadow: colors.glow,
            borderRadius: 12,
            padding: '12px 16px',
            display: 'flex',
            gap: 12,
            alignItems: 'center',
        }}>
            <div style={{
                fontSize: '2rem',
                width: 48, height: 48,
                borderRadius: '50%',
                background: `${badge.color}20`,
                border: `2px solid ${badge.color}`,
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                flexShrink: 0,
            }}>
                {badge.icon}
            </div>
            <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 2 }}>
                    <span style={{ fontWeight: 700, fontSize: '0.9rem' }}>{badge.name}</span>
                    <span style={{
                        fontSize: '0.65rem', fontWeight: 700, textTransform: 'uppercase',
                        color: colors.border, letterSpacing: '0.05em',
                    }}>
                        {badge.rarity}
                    </span>
                </div>
                <div style={{ color: 'var(--text-secondary)', fontSize: '0.8rem' }}>{badge.description}</div>
                <div style={{ color: '#f59e0b', fontSize: '0.75rem', fontWeight: 600, marginTop: 3 }}>
                    +{badge.xp_reward} XP 🏆
                </div>
            </div>
        </div>
    )
}

// ── XP Bar component ──────────────────────────────────────────────────────────
export function XPBar({ result }: { result: GamificationResult }) {
    const [animatedPct, setAnimatedPct] = useState(0)
    const prevPct = useRef(0)

    useEffect(() => {
        // Animate from previous pct to new pct
        const start = prevPct.current
        const end = result.level_info.progress_pct
        prevPct.current = end

        let frame = 0
        const totalFrames = 60
        const animate = () => {
            frame++
            const progress = frame / totalFrames
            const eased = 1 - Math.pow(1 - progress, 3) // ease-out-cubic
            setAnimatedPct(start + (end - start) * eased)
            if (frame < totalFrames) requestAnimationFrame(animate)
        }
        requestAnimationFrame(animate)
    }, [result.level_info.progress_pct])

    return (
        <div style={{
            background: 'rgba(5,5,16,0.6)',
            border: '1px solid var(--border)',
            borderRadius: 12,
            padding: '14px 16px',
        }}>
            {/* Level + XP earned */}
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <span style={{ fontSize: '1.4rem' }}>{result.level_info.icon}</span>
                    <div>
                        <div style={{ fontWeight: 700, fontSize: '0.9rem' }}>
                            {result.level_info.title}
                            {result.leveled_up && (
                                <span className="animate-in" style={{
                                    marginLeft: 8, fontSize: '0.7rem', fontWeight: 700,
                                    color: '#f59e0b', background: 'rgba(245,158,11,0.15)',
                                    border: '1px solid rgba(245,158,11,0.4)', borderRadius: 4,
                                    padding: '1px 6px',
                                }}>
                                    ⬆ SEVİYE ATLADI!
                                </span>
                            )}
                        </div>
                        <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                            Seviye {result.level_info.level} · {result.total_xp} XP toplam
                        </div>
                    </div>
                </div>
                <div style={{
                    fontSize: '0.9rem', fontWeight: 700, color: '#22c55e',
                    background: 'rgba(34,197,94,0.1)', border: '1px solid rgba(34,197,94,0.3)',
                    borderRadius: 8, padding: '4px 10px',
                }}>
                    +{result.xp_earned} XP ✨
                </div>
            </div>

            {/* Progress bar */}
            <div style={{
                height: 8, borderRadius: 4,
                background: 'rgba(255,255,255,0.08)',
                overflow: 'hidden',
            }}>
                <div style={{
                    height: '100%',
                    width: `${animatedPct}%`,
                    background: 'linear-gradient(90deg, var(--primary) 0%, var(--primary-light) 100%)',
                    borderRadius: 4,
                    boxShadow: '0 0 8px rgba(124,58,237,0.6)',
                    transition: 'width 0.1s linear',
                }} />
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 4, fontSize: '0.7rem', color: 'var(--text-muted)' }}>
                <span>{result.total_xp} XP</span>
                <span>{result.level_info.xp_for_next} XP'ye kadar</span>
            </div>
        </div>
    )
}

// ── Badge Popup overlay ───────────────────────────────────────────────────────
export function BadgePopup({
    result,
    onClose,
}: {
    result: GamificationResult | null
    onClose: () => void
}) {
    const [visible, setVisible] = useState(false)

    useEffect(() => {
        if (result && (result.newly_unlocked_badges.length > 0 || result.leveled_up)) {
            setVisible(true)
            // Auto-close after 8 seconds
            const t = setTimeout(() => { setVisible(false); setTimeout(onClose, 400) }, 8000)
            return () => clearTimeout(t)
        }
    }, [result])

    if (!visible || !result) return null

    const hasBadges = result.newly_unlocked_badges.length > 0

    return (
        <div
            onClick={() => { setVisible(false); setTimeout(onClose, 400) }}
            style={{
                position: 'fixed',
                bottom: 24, right: 24,
                zIndex: 1000,
                display: 'flex',
                flexDirection: 'column',
                gap: 10,
                maxWidth: 340,
                animation: 'slideInRight 0.4s cubic-bezier(0.34,1.56,0.64,1)',
                cursor: 'pointer',
            }}
        >
            {/* XP Bar */}
            <XPBar result={result} />

            {/* Badges */}
            {hasBadges && (
                <div style={{
                    background: 'rgba(5,5,16,0.95)',
                    border: '1px solid var(--border)',
                    borderRadius: 12,
                    padding: '12px 14px',
                    backdropFilter: 'blur(20px)',
                }}>
                    <div style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--text-muted)', marginBottom: 10 }}>
                        🎖️ YENİ ROZET{result.newly_unlocked_badges.length > 1 ? 'LER' : ''} KAZANILDI!
                    </div>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                        {result.newly_unlocked_badges.map((badge, i) => (
                            <BadgeCard key={badge.id} badge={badge} index={i} />
                        ))}
                    </div>
                </div>
            )}

            <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', textAlign: 'center' }}>
                Kapatmak için tıkla
            </div>
        </div>
    )
}

// ── Hook: useGamification ─────────────────────────────────────────────────────
export function useGamification() {
    const [gamResult, setGamResult] = useState<GamificationResult | null>(null)

    const earnXP = async (params: {
        quality_score: number
        bugs_found: number
        security_issues: number
        code_smells: number
        readability_score: number
        socratic_used?: boolean
    }) => {
        try {
            const userId = localStorage.getItem('user_id') ?? 'anonymous'
            const resp = await fetch('/api/v1/gamification/xp', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ user_id: userId, ...params }),
            })
            if (resp.ok) {
                const data: GamificationResult = await resp.json()
                setGamResult(data)
                return data
            }
        } catch {
            // Non-blocking — gamification failure never breaks the main flow
        }
        return null
    }

    const clearResult = () => setGamResult(null)

    return { gamResult, earnXP, clearResult }
}
