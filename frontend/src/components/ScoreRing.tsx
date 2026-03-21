import type { QualityScore } from '@/types/api'

interface Props {
    score: QualityScore
    size?: number
}

function getColor(value: number): string {
    if (value >= 80) return '#22c55e'
    if (value >= 65) return '#06b6d4'
    if (value >= 50) return '#eab308'
    if (value >= 35) return '#f97316'
    return '#ef4444'
}

function getLabel(value: number): string {
    if (value >= 85) return 'Mükemmel'
    if (value >= 70) return 'İyi'
    if (value >= 55) return 'Orta'
    if (value >= 40) return 'Gelişmeli'
    return 'Kritik'
}

function MiniBar({ label, value }: { label: string; value: number }) {
    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>{label}</span>
                <span style={{ fontSize: '0.75rem', fontWeight: 600, color: getColor(value) }}>{value}</span>
            </div>
            <div className="progress-bar-track">
                <div
                    className="progress-bar-fill"
                    style={{ width: `${value}%`, background: getColor(value) }}
                />
            </div>
        </div>
    )
}

const RADIUS = 54
const CIRCUMFERENCE = 2 * Math.PI * RADIUS

export default function ScoreRing({ score, size = 160 }: Props) {
    const pct = Math.max(0, Math.min(100, score.overall))
    const color = getColor(pct)
    const strokeDash = (pct / 100) * CIRCUMFERENCE
    const strokeGap = CIRCUMFERENCE - strokeDash

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
            {/* Ring */}
            <div style={{ display: 'flex', justifyContent: 'center' }}>
                <div className="score-ring-container" style={{ width: size, height: size }}>
                    <svg width={size} height={size} viewBox="0 0 128 128" style={{ transform: 'rotate(-90deg)' }}>
                        {/* Track */}
                        <circle cx="64" cy="64" r={RADIUS} fill="none" stroke="rgba(255,255,255,0.06)" strokeWidth="10" />
                        {/* Fill */}
                        <circle
                            cx="64" cy="64" r={RADIUS}
                            fill="none"
                            stroke={color}
                            strokeWidth="10"
                            strokeLinecap="round"
                            strokeDasharray={`${strokeDash} ${strokeGap}`}
                            style={{ transition: 'stroke-dasharray 0.8s cubic-bezier(0.4,0,0.2,1)' }}
                        />
                    </svg>
                    {/* Center label */}
                    <div className="score-label">
                        <div style={{ fontSize: '2rem', fontWeight: 700, color, lineHeight: 1 }}>{pct}</div>
                        <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)', marginTop: 2 }}>
                            {score.grade}
                        </div>
                        <div style={{ fontSize: '0.65rem', color, opacity: 0.8 }}>{getLabel(pct)}</div>
                    </div>
                </div>
            </div>

            {/* Sub-scores */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                <MiniBar label="🏗 Maintainability" value={score.maintainability} />
                <MiniBar label="🔄 Complexity" value={score.complexity} />
                <MiniBar label="🔒 Security" value={score.security} />
                <MiniBar label="📖 Readability" value={score.readability} />
                <MiniBar label="🧠 AI Semantic" value={score.ai_semantic} />
            </div>
        </div>
    )
}
