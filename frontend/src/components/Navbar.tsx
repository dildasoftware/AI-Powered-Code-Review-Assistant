import { Link, useLocation } from 'react-router-dom'
import clsx from 'clsx'

const NAV_ITEMS = [
    { label: 'Kod İnceleme', href: '/', icon: '⚡' },
    { label: 'Geçmiş', href: '/history', icon: '📁' },
    { label: 'Öğretmen Paneli', href: '/teacher', icon: '👩‍🏫' },
    { label: 'Giriş Yap', href: '/login', icon: '🔐' },
]

export default function Navbar() {
    const { pathname } = useLocation()

    return (
        <header style={{
            height: 'var(--header-height)',
            borderBottom: '1px solid var(--border)',
            background: 'rgba(5,5,16,0.8)',
            backdropFilter: 'blur(12px)',
            position: 'sticky',
            top: 0,
            zIndex: 100,
            display: 'flex',
            alignItems: 'center',
            padding: '0 24px',
            justifyContent: 'space-between',
        }}>
            {/* Logo */}
            <Link to="/" style={{ textDecoration: 'none', display: 'flex', alignItems: 'center', gap: 10 }}>
                <div style={{
                    width: 32, height: 32, borderRadius: 8,
                    background: 'linear-gradient(135deg, var(--primary), var(--accent))',
                    display: 'flex', alignItems: 'center', justifyContent: 'center',
                    fontSize: 16, boxShadow: 'var(--shadow-glow)',
                }}>🔍</div>
                <span style={{ fontWeight: 700, fontSize: '1.05rem', letterSpacing: '-0.02em' }}>
                    <span className="gradient-text">CodeReview</span>
                    <span style={{ color: 'var(--text-secondary)', fontWeight: 400 }}> AI</span>
                </span>
            </Link>

            {/* Nav */}
            <nav style={{ display: 'flex', gap: 4 }}>
                {NAV_ITEMS.map((item) => (
                    <Link
                        key={item.href}
                        to={item.href}
                        className={clsx('btn btn-ghost btn-sm', pathname === item.href && 'active')}
                        style={{
                            color: pathname === item.href ? 'var(--text-primary)' : undefined,
                            background: pathname === item.href ? 'rgba(124,58,237,0.12)' : undefined,
                            borderRadius: 'var(--radius-sm)',
                        }}
                    >
                        <span>{item.icon}</span>
                        {item.label}
                    </Link>
                ))}
            </nav>
        </header>
    )
}
