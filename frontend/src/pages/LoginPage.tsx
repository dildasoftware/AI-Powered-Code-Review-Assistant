import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { api } from '@/api/client'

type Mode = 'login' | 'register'

export default function LoginPage() {
    const [mode, setMode] = useState<Mode>('login')
    const [email, setEmail] = useState('')
    const [username, setUsername] = useState('')
    const [password, setPassword] = useState('')
    const [role, setRole] = useState<'student' | 'teacher'>('student')
    const [error, setError] = useState('')
    const navigate = useNavigate()

    const mutation = useMutation({
        mutationFn: async () => {
            if (mode === 'login') {
                return api.login(email, password)
            }
            return api.register(email, username, password, role)
        },
        onSuccess: () => navigate('/'),
        onError: (err: any) => {
            setError(err.response?.data?.detail ?? 'Bir hata oluştu.')
        },
    })

    return (
        <div style={{
            minHeight: 'calc(100vh - var(--header-height))',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            padding: 24,
        }}>
            <div className="glass-card animate-in" style={{ width: '100%', maxWidth: 440, padding: 32 }}>
                {/* Header */}
                <div style={{ textAlign: 'center', marginBottom: 28 }}>
                    <div style={{
                        width: 56, height: 56, borderRadius: 16,
                        background: 'linear-gradient(135deg, var(--primary), var(--accent))',
                        display: 'flex', alignItems: 'center', justifyContent: 'center',
                        fontSize: 28, margin: '0 auto 14px', boxShadow: 'var(--shadow-glow)',
                    }}>🔍</div>
                    <h1 style={{ fontSize: '1.5rem', fontWeight: 700, marginBottom: 6 }}>
                        <span className="gradient-text">CodeReview AI</span>
                    </h1>
                    <p style={{ color: 'var(--text-secondary)', fontSize: '0.875rem' }}>
                        {mode === 'login' ? 'Hesabına giriş yap' : 'Yeni hesap oluştur'}
                    </p>
                </div>

                {/* Mode switcher */}
                <div className="tab-group" style={{ marginBottom: 24 }}>
                    <button className={`tab ${mode === 'login' ? 'active' : ''}`} onClick={() => { setMode('login'); setError('') }}>
                        Giriş Yap
                    </button>
                    <button className={`tab ${mode === 'register' ? 'active' : ''}`} onClick={() => { setMode('register'); setError('') }}>
                        Kayıt Ol
                    </button>
                </div>

                {/* Form */}
                <form
                    onSubmit={(e) => { e.preventDefault(); mutation.mutate() }}
                    style={{ display: 'flex', flexDirection: 'column', gap: 14 }}
                >
                    <div>
                        <label style={{ display: 'block', fontSize: '0.8rem', color: 'var(--text-secondary)', marginBottom: 6 }}>
                            E-posta
                        </label>
                        <input
                            className="input-field"
                            type="email" required
                            value={email}
                            onChange={(e) => setEmail(e.target.value)}
                            placeholder="ornek@email.com"
                        />
                    </div>

                    {mode === 'register' && (
                        <>
                            <div>
                                <label style={{ display: 'block', fontSize: '0.8rem', color: 'var(--text-secondary)', marginBottom: 6 }}>
                                    Kullanıcı Adı
                                </label>
                                <input
                                    className="input-field"
                                    type="text" required minLength={3}
                                    value={username}
                                    onChange={(e) => setUsername(e.target.value)}
                                    placeholder="kullanici_adi"
                                />
                            </div>
                            <div>
                                <label style={{ display: 'block', fontSize: '0.8rem', color: 'var(--text-secondary)', marginBottom: 6 }}>
                                    Rol
                                </label>
                                <div style={{ display: 'flex', gap: 8 }}>
                                    {(['student', 'teacher'] as const).map((r) => (
                                        <button
                                            key={r}
                                            type="button"
                                            className={`btn btn-sm ${role === r ? 'btn-primary' : 'btn-secondary'}`}
                                            onClick={() => setRole(r)}
                                            style={{ flex: 1 }}
                                        >
                                            {r === 'student' ? '🎓 Öğrenci' : '👨‍🏫 Öğretmen'}
                                        </button>
                                    ))}
                                </div>
                            </div>
                        </>
                    )}

                    <div>
                        <label style={{ display: 'block', fontSize: '0.8rem', color: 'var(--text-secondary)', marginBottom: 6 }}>
                            Şifre
                        </label>
                        <input
                            className="input-field"
                            type="password" required minLength={8}
                            value={password}
                            onChange={(e) => setPassword(e.target.value)}
                            placeholder="En az 8 karakter"
                        />
                    </div>

                    {error && (
                        <div style={{
                            padding: '10px 14px', borderRadius: 8, fontSize: '0.85rem',
                            background: 'rgba(239,68,68,0.1)', border: '1px solid rgba(239,68,68,0.3)',
                            color: '#fca5a5',
                        }}>
                            ⚠️ {error}
                        </div>
                    )}

                    <button
                        type="submit"
                        className="btn btn-primary w-full"
                        disabled={mutation.isPending}
                        style={{ justifyContent: 'center', marginTop: 8 }}
                    >
                        {mutation.isPending ? (
                            <><span className="spin">⟳</span> İşleniyor...</>
                        ) : mode === 'login' ? 'Giriş Yap' : 'Hesap Oluştur'}
                    </button>
                </form>

                <div style={{ marginTop: 20, textAlign: 'center', fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                    {mode === 'login' ? 'Hesabın yok mu?' : 'Zaten hesabın var mı?'}{' '}
                    <button
                        className="btn btn-ghost"
                        style={{ padding: '2px 6px', fontSize: '0.8rem', color: 'var(--text-accent)' }}
                        onClick={() => { setMode(mode === 'login' ? 'register' : 'login'); setError('') }}
                    >
                        {mode === 'login' ? 'Kayıt ol' : 'Giriş yap'}
                    </button>
                </div>
            </div>
        </div>
    )
}
