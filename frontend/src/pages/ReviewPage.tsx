import { useState, useCallback, useEffect } from 'react'
import { useMutation } from '@tanstack/react-query'
import { workspaceApi, WorkspaceFile } from '@/api/workspace'
import FileExplorer from '@/components/FileExplorer'
import clsx from 'clsx'
import Editor, { DiffEditor } from '@monaco-editor/react'
import { api } from '@/api/client'
import type { FeedbackReport, StudentLevel, ProgressEvent } from '@/types/api'
import ScoreRing from '@/components/ScoreRing'
import FindingPanel from '@/components/FindingPanel'
import SocraticChat from '@/components/SocraticChat'
import { BadgePopup, useGamification } from '@/components/GamificationOverlay'
import { useAnalysisProgress } from '@/hooks/useAnalysisProgress'
import InteractiveTerminal from '@/components/InteractiveTerminal'

const EXAMPLE_CODE = `def factorial(n):
    return n * factorial(n - 1)

password = "supersecret123"

import os
import sys

def long_function():
    x1, x2, x3 = 1, 2, 3
    if True:
        for i in range(10):
            while True:
                if True:
                    magic = 42
    return magic
`

const LEVELS: { value: StudentLevel; label: string }[] = [
    { value: 'beginner', label: '🌱 Başlangıç' },
    { value: 'intermediate', label: '📚 Orta' },
    { value: 'advanced', label: '🚀 İleri' },
]

// ── Console Output Panel (Static) ──────────────────────────────────
function ConsolePanel({ res, onClose }: { res: any; onClose?: () => void }) {
    if (!res) return null
    return (
        <div style={{
            height: '180px',
            background: '#05050f',
            borderTop: '1px solid var(--border)',
            display: 'flex',
            flexDirection: 'column',
            fontFamily: 'var(--font-mono)',
            animation: 'slideUp 0.3s ease-out',
            zIndex: 10
        }}>
            <div style={{
                padding: '6px 12px',
                background: 'rgba(255,255,255,0.03)',
                borderBottom: '1px solid rgba(255,255,255,0.05)',
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center'
            }}>
                <div style={{ fontSize: '0.7rem', fontWeight: 600, color: 'var(--text-accent)', display: 'flex', alignItems: 'center', gap: 6 }}>
                    <span style={{ fontSize: '1rem' }}>📺</span> ÇIKIŞ (CONSOLE)
                </div>
                <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                    {res.output?.includes('Analiz panelinde (statik yürütme) klavye girişi') ? (
                        <span className="badge badge-medium" style={{ fontSize: '0.6rem', padding: '1px 6px' }}>
                            INPUT REQUIRED
                        </span>
                    ) : (
                        <span className={`badge ${res.success ? 'badge-low' : 'badge-critical'}`} style={{ fontSize: '0.6rem', padding: '1px 6px' }}>
                            {res.success ? 'SUCCESS' : 'RUNTIME ERROR'}
                        </span>
                    )}
                    {onClose && (
                        <button onClick={onClose} style={{ background: 'none', border: 'none', color: 'var(--text-muted)', cursor: 'pointer', fontSize: '14px' }}>✕</button>
                    )}
                </div>
            </div>
            <div style={{ flex: 1, padding: '12px', overflowY: 'auto', fontSize: '13px', lineHeight: '1.6' }}>
                {res.output && <div style={{ color: '#a7f3d0', whiteSpace: 'pre-wrap' }}>{res.output}</div>}
                {res.error && (
                    <div style={{ color: '#fca5a5', whiteSpace: 'pre-wrap', marginTop: res.output ? 8 : 0 }}>
                        {res.error}
                    </div>
                )}
                {!res.output && !res.error && (
                    <div style={{ color: 'var(--text-muted)', fontStyle: 'italic' }}>[Program sessizce sona erdi]</div>
                )}
            </div>
        </div>
    )
}


type RightPanel = 'findings' | 'socratic'

export default function ReviewPage() {
    const [code, setCode] = useState(EXAMPLE_CODE)
    const [language, setLanguage] = useState<'python' | 'javascript'>('python')
    const [level, setLevel] = useState<StudentLevel>('beginner')
    const [goal, setGoal] = useState('')
    const [diffMode, setDiffMode] = useState(false)
    const [report, setReport] = useState<FeedbackReport | null>(null)
    const [rightPanel, setRightPanel] = useState<RightPanel>('findings')
    const [submissionId, setSubmissionId] = useState<string | null>(null)
    const { wsProgress, setCompleted } = useAnalysisProgress(submissionId)
    // Map wsProgress to the shape expected by the UI
    const progress: ProgressEvent | null = wsProgress.status !== 'idle' ? {
        status: wsProgress.status === 'running' ? 'processing' : 'completed',
        step: wsProgress.step,
        progress: wsProgress.progress,
    } : null

    const [workspaceId, setWorkspaceId] = useState<string | null>(null)
    const [files, setFiles] = useState<WorkspaceFile[]>([])
    const [activeFilePath, setActiveFilePath] = useState<string | null>(null)
    const [isTerminalOpen, setIsTerminalOpen] = useState(false)
    const [isConsoleOpen, setIsConsoleOpen] = useState(false)

    // Automatically open console if there's an execution result
    useEffect(() => {
        if (report?.execution_result) {
            setIsConsoleOpen(true)
        }
    }, [report])


    // Sync FileExplorer state
    useEffect(() => {
        async function init() {
            try {
                const { workspace_id } = await workspaceApi.createWorkspace()
                setWorkspaceId(workspace_id)
                const { files: wFiles } = await workspaceApi.listFiles(workspace_id)
                setFiles(wFiles)
                if (wFiles.length > 0) {
                    setActiveFilePath(wFiles[0].path)
                    const { content } = await workspaceApi.readFile(workspace_id, wFiles[0].path)
                    setCode(content)
                }
            } catch (err) {
                console.error("Failed to init workspace", err)
            }
        }
        init()
    }, [])

    const handleFileSelect = async (path: string) => {
        if (!workspaceId) return
        try {
            if (activeFilePath) {
                await workspaceApi.writeFile(workspaceId, activeFilePath, code)
            }
            setActiveFilePath(path)
            const { content } = await workspaceApi.readFile(workspaceId, path)
            setCode(content)
        } catch (err) {
            console.error("Failed to read file", err)
        }
    }

    const handleCreateFile = async (name: string) => {
        if (!workspaceId) return
        const path = name
        try {
            await workspaceApi.writeFile(workspaceId, path, '# Yeni Dosya\n')
            const { files: wFiles } = await workspaceApi.listFiles(workspaceId)
            setFiles(wFiles)
            handleFileSelect(path)
        } catch (err) {
            console.error("Create fail", err)
        }
    }

    const handleDeleteFile = async (path: string) => {
        if (!workspaceId) return
        try {
            await workspaceApi.deleteFile(workspaceId, path)
            const { files: wFiles } = await workspaceApi.listFiles(workspaceId)
            setFiles(wFiles)
            if (activeFilePath === path) {
                setCode('')
                setActiveFilePath(wFiles.length > 0 ? wFiles[0].path : null)
                if (wFiles.length > 0) {
                    const { content } = await workspaceApi.readFile(workspaceId, wFiles[0].path)
                    setCode(content)
                }
            }
        } catch (err) {
            console.error("Delete fail", err)
        }
    }

    const { gamResult, earnXP, clearResult } = useGamification()

    const mutation = useMutation({
        mutationFn: async (clientSubId: string) => {
            // Restore actual AI execution pipeline
            const resp = await api.submitCode({
                client_submission_id: clientSubId,
                code,
                language: language,
                student_level: level,
                assignment_goal: goal,
            })
            return resp
        },
        onSuccess: (data: any) => {
            // Backend returns SubmissionResponse directly 
            // Map it back to FeedbackReport shape with safety nets
            const mappedReport: FeedbackReport = {
                submission_id: data?.submission_id ?? crypto.randomUUID(),
                quality_score: data?.quality_score ?? {
                    overall: 0,
                    maintainability: 0,
                    complexity: 0,
                    security: 0,
                    readability: 0,
                    ai_semantic: 0,
                    grade: 'N/A'
                },
                bugs: (data?.bugs ?? []).map((f: any) => ({
                    id: f?.id ?? Math.random().toString(),
                    severity: f?.severity ?? 'medium',
                    location: { line: f?.line ?? 0 },
                    title: f?.title ?? 'Bulgu',
                    description: f?.description ?? '',
                    educational_explanation: f?.educational_explanation ?? '',
                    fix_guidance: f?.fix_guidance ?? '',
                    learning_connection: '',
                    source: f?.source ?? 'static',
                    confidence: f?.confidence ?? 0.8,
                    confidence_tier: f?.confidence_tier ?? 'high',
                    evidence: [],
                })),
                code_smells: (data?.code_smells ?? []).map((f: any) => ({
                    id: f?.id ?? Math.random().toString(),
                    smell_type: f?.type ?? 'code_smell',
                    location: { line: f?.line ?? 0 },
                    title: f?.title ?? 'Smell',
                    description: f?.description ?? '',
                    refactoring_hint: f?.fix_guidance ?? '',
                    source: f?.source ?? 'static',
                    confidence: f?.confidence ?? 0.8,
                    confidence_tier: f?.confidence_tier ?? 'high',
                })),
                security_issues: (data?.security_issues ?? []).map((f: any) => ({
                    id: f?.id ?? Math.random().toString(),
                    severity: f?.severity ?? 'medium',
                    location: { line: f?.line ?? 0 },
                    title: f?.title ?? 'Vulnerability',
                    description: f?.description ?? '',
                    vulnerability_simulation: f?.educational_explanation ?? '',
                    remediation: f?.fix_guidance ?? '',
                    source: f?.source ?? 'static',
                    confidence: f?.confidence ?? 0.8,
                    confidence_tier: f?.confidence_tier ?? 'high',
                })),
                suggestions: (data?.suggestions ?? []).map((f: any) => ({
                    id: f?.id ?? Math.random().toString(),
                    category: f?.type ?? 'best_practice',
                    title: f?.title ?? 'Suggestion',
                    description: f?.description ?? '',
                    example: f?.educational_explanation ?? '',
                    source: f?.source ?? 'static',
                    confidence: f?.confidence ?? 0.8,
                })),
                test_suggestions: (data?.test_suggestions ?? []).map((t: any) => ({
                    test_name: t?.test_name ?? 'Test',
                    description: t?.description ?? '',
                    edge_case: t?.edge_case ?? false,
                })),
                ai_summary: data?.ai_summary ?? 'Analiz tamamlandı.',
                intent_analysis: data?.intent_analysis ?? '',
                intent_gap: data?.intent_gap ?? '',
                total_findings: data?.total_findings ?? 0,
                visible_findings: data?.visible_findings ?? 0,
                analysis_duration_ms: data?.analysis_duration_ms ?? 0,
                ai_available: data?.ai_available ?? true,
                refactored_code: data?.refactored_code ?? '',
                execution_result: data?.execution_result,
            }

            setReport(mappedReport)
            setCompleted()

            // Gamification engine triggers when analysis finishes
            if (data?.quality_score) {
                earnXP({
                    quality_score: data.quality_score.overall ?? 0,
                    bugs_found: (data.bugs ?? []).length,
                    security_issues: (data.security_issues ?? []).length,
                    code_smells: (data.code_smells ?? []).length,
                    readability_score: data.quality_score.readability ?? 0,
                })
            }
        },
        onError: (err: any) => {
            console.error("Analysis Error:", err)
        }
    })



    const handleSubmit = useCallback(() => {
        // ── Soft Language Check ────────────────────────────────
        const hasPythonDef = code.includes('def ')
        const hasJSLet = code.includes('let ') || code.includes('const ')

        if (language === 'javascript' && hasPythonDef && !code.includes('//')) {
            if (!confirm("⚠️ JavaScript seçili ama kodun Python gibi duruyor. Yine de devam etmek istiyor musun?")) return;
        }

        if (language === 'python' && hasJSLet && !code.includes('#')) {
            if (!confirm("⚠️ Python seçili ama kodun JavaScript gibi duruyor. Devam edilsin mi?")) return;
        }


        mutation.reset()
        setReport(null)
        const newSubId = crypto.randomUUID()
        setSubmissionId(newSubId)
        mutation.mutate(newSubId)

    }, [mutation, code, language])

    const isLoading = mutation.isPending

    return (
        <>
            <div style={{
                display: 'grid',
                gridTemplateColumns: '240px 1fr 320px 360px',
                gridTemplateRows: '1fr',
                gap: 0,
                height: 'calc(100vh - var(--header-height))',
                overflow: 'hidden',
            }}>
                {/* ── File Explorer ────────────────────────────── */}
                <FileExplorer
                    files={files}
                    activeFile={activeFilePath}
                    onFileSelect={handleFileSelect}
                    onCreateFile={handleCreateFile}
                    onDeleteFile={handleDeleteFile}
                />

                {/* ── Left: Code Editor ────────────────────────────── */}
                <div style={{ display: 'flex', flexDirection: 'column', borderRight: '1px solid var(--border)', overflow: 'hidden', height: '100%' }}>
                    {/* Toolbar */}
                    <div style={{
                        padding: '12px 16px',
                        borderBottom: '1px solid var(--border)',
                        display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap',
                        background: 'rgba(5,5,16,0.5)',
                        flexShrink: 0,
                    }}>
                        {/* Level */}
                        <div style={{ display: 'flex', gap: 4 }}>
                            {LEVELS.map((l) => (
                                <button
                                    key={l.value}
                                    className={`btn btn-sm ${level === l.value ? 'btn-primary' : 'btn-secondary'}`}
                                    onClick={() => setLevel(l.value)}
                                >
                                    {l.label}
                                </button>
                            ))}
                        </div>

                        {/* Language Selector */}
                        <select
                            className="bg-purple-900 border border-purple-500 rounded px-3 py-1 text-sm font-medium mr-4 outline-none text-white"
                            value={language}
                            onChange={(e) => setLanguage(e.target.value as 'python' | 'javascript')}
                        >
                            <option value="python">Python</option>
                            <option value="javascript">JavaScript</option>
                        </select>

                        {/* Goal */}
                        <input
                            className="input-field"
                            value={goal}
                            onChange={(e) => setGoal(e.target.value)}
                            placeholder="Ödev hedefi (isteğe bağlı)"
                            style={{ flex: 1, minWidth: 200 }}
                        />

                        {/* Submit */}
                        <button
                            className="btn btn-primary"
                            onClick={handleSubmit}
                            disabled={isLoading || !code.trim()}
                            style={{ flexShrink: 0 }}
                        >
                            {isLoading ? (
                                <><span className="spin">⟳</span> Analiz ediliyor…</>
                            ) : (
                                <><span>⚡</span> Analiz Et</>
                            )}
                        </button>
                        {report && report.refactored_code && (
                            <button
                                className={clsx('btn', diffMode ? 'btn-primary' : 'btn-ghost')}
                                onClick={() => setDiffMode(!diffMode)}
                                style={{ padding: '8px 16px', fontSize: '0.85rem' }}
                            >
                                {diffMode ? '📝 Editöre Dön' : '🆚 Kod Karşılaştırma'}
                            </button>
                        )}
                        <button
                            className={clsx('btn', isTerminalOpen ? 'btn-primary' : 'btn-ghost')}
                            onClick={() => setIsTerminalOpen(!isTerminalOpen)}
                            style={{ padding: '8px 16px', fontSize: '0.85rem' }}
                        >
                            💬 Terminal
                        </button>
                    </div>

                    {/* Progress bar */}
                    {progress && progress.status === 'processing' && (
                        <div style={{ padding: '0 0 0 0', flexShrink: 0 }}>
                            <div className="progress-bar-track" style={{ borderRadius: 0, height: 3 }}>
                                <div
                                    className="progress-bar-fill"
                                    style={{ width: `${progress.progress ?? 30}%` }}
                                />
                            </div>
                        </div>
                    )}

                    {/* Monaco Editor & Terminal Container */}
                    <div style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden', minHeight: 0, position: 'relative' }}>
                        <div className="glass-card" style={{ padding: 4, flex: 1, overflow: 'hidden', display: 'flex', flexDirection: 'column', minHeight: '100px' }}>
                        {diffMode && report?.refactored_code ? (
                            <DiffEditor
                                height="100%"
                                language={language}
                                original={code}
                                modified={report.refactored_code}
                                theme="vs-dark"
                                options={{
                                    renderSideBySide: true,
                                    readOnly: true,
                                    minimap: { enabled: false },
                                    fontSize: 13,
                                    scrollBeyondLastLine: false,
                                }}
                            />
                        ) : (
                            <Editor
                                height="100%"
                                language={language}
                                value={code}
                                onChange={(val) => setCode(val ?? '')}
                                theme="vs-dark"
                                options={{
                                    fontSize: 14,
                                    fontFamily: 'JetBrains Mono, Fira Code, monospace',
                                    fontLigatures: true,
                                    minimap: { enabled: false },
                                    scrollBeyondLastLine: false,
                                    padding: { top: 16 },
                                    lineNumbers: 'on',
                                    renderLineHighlight: 'gutter',
                                    smoothScrolling: true,
                                    cursorSmoothCaretAnimation: 'on',
                                    bracketPairColorization: { enabled: true },
                                    wordWrap: 'on',
                                }}
                            />
                        )}
                    </div>

                    {isConsoleOpen && report?.execution_result && (
                        <div style={{ flexShrink: 0 }}>
                            <ConsolePanel 
                                res={report.execution_result} 
                                onClose={() => setIsConsoleOpen(false)} 
                            />
                        </div>
                    )}

                    {isTerminalOpen && (
                        <div style={{ height: '300px', display: 'flex', flexDirection: 'column', flexShrink: 0, borderTop: '2px solid var(--primary)', background: '#05050f', zIndex: 10 }}>
                            {workspaceId ? (
                                <InteractiveTerminal 
                                    workspaceId={workspaceId} 
                                    onClose={() => setIsTerminalOpen(false)} 
                                    initCommand={language === 'python' ? 'python main.py' : 'node main.js'}
                                />
                            ) : (
                                <div style={{ height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-muted)' }}>
                                    <span className="spin" style={{ marginRight: 8 }}>⟳</span> Çalışma alanı hazırlanıyor...
                                </div>
                            )}
                        </div>
                    )}
                </div>
            </div>

                {/* ── Middle: Score + Action ────────────────────────── */}
                <div style={{
                    display: 'flex', flexDirection: 'column', gap: 0,
                    borderRight: '1px solid var(--border)',
                    overflow: 'hidden',
                }}>
                    {/* Score Panel */}
                    <div style={{
                        padding: 20, borderBottom: '1px solid var(--border)',
                        background: 'rgba(5,5,16,0.3)', flexShrink: 0,
                    }}>
                        {report ? (
                            <div className="animate-in">
                                <div style={{ fontWeight: 600, marginBottom: 16, fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
                                    📊 Kalite Skoru
                                </div>
                                <ScoreRing score={report.quality_score} size={150} />
                            </div>
                        ) : (
                            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', padding: '30px 0', color: 'var(--text-muted)' }}>
                                {isLoading ? (
                                    <>
                                        <span style={{ fontSize: '2rem', animation: 'spin 2s linear infinite', display: 'inline-block' }}>⚙️</span>
                                        <span style={{ marginTop: 12, fontSize: '0.875rem' }}>Analiz ediliyor...</span>
                                        {progress?.step && (
                                            <span style={{ marginTop: 4, fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                                                {progress.step}
                                            </span>
                                        )}
                                    </>
                                ) : (
                                    <>
                                        <span style={{ fontSize: '3rem', opacity: 0.3 }}>📊</span>
                                        <span style={{ marginTop: 8, fontSize: '0.875rem' }}>Analiz bekleniyor</span>
                                    </>
                                )}
                            </div>
                        )}
                    </div>

                    {/* Panel switcher */}
                    <div style={{
                        padding: '12px 16px', borderBottom: '1px solid var(--border)',
                        flexShrink: 0,
                    }}>
                        <div className="tab-group">
                            <button
                                className={`tab ${rightPanel === 'findings' ? 'active' : ''}`}
                                onClick={() => setRightPanel('findings')}
                            >🐛 Bulgular</button>
                            <button
                                className={`tab ${rightPanel === 'socratic' ? 'active' : ''}`}
                                onClick={() => setRightPanel('socratic')}
                            >🦉 Tutor</button>
                        </div>
                    </div>

                    {/* Error */}
                    {mutation.isError && (
                        <div style={{
                            margin: 12, padding: 12,
                            background: 'rgba(239,68,68,0.1)',
                            border: '1px solid rgba(239,68,68,0.3)',
                            borderRadius: 8, color: '#fca5a5', fontSize: '0.8rem',
                        }}>
                            ⚠️ Hata: {(mutation.error as any)?.message || "Analiz başarısız. Backend çalışıyor mu?"}
                        </div>
                    )}


                    {/* Welcome card */}
                    {!report && !isLoading && !mutation.isError && (
                        <div style={{ padding: 20, flex: 1, overflowY: 'auto' }}>
                            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                                {[
                                    { icon: '🐛', title: 'Bug Tespiti', desc: 'AST + Pylint + AI cross-check' },
                                    { icon: '🔒', title: 'Güvenlik Taraması', desc: 'Bandit + Vulnerability simülasyonu' },
                                    { icon: '🧠', title: 'AI Semantic Analiz', desc: 'GPT-4o-mini + Hallucination kontrolü' },
                                    { icon: '🦉', title: 'Socratic Tutor', desc: 'Cevap değil, yolu öğretir' },
                                ].map((f) => (
                                    <div key={f.title} className="glass-card" style={{ padding: '12px 16px', display: 'flex', gap: 12, alignItems: 'flex-start' }}>
                                        <span style={{ fontSize: '1.5rem', flexShrink: 0 }}>{f.icon}</span>
                                        <div>
                                            <div style={{ fontWeight: 600, fontSize: '0.875rem' }}>{f.title}</div>
                                            <div style={{ color: 'var(--text-secondary)', fontSize: '0.8rem', marginTop: 2 }}>{f.desc}</div>
                                        </div>
                                    </div>
                                ))}
                            </div>
                        </div>
                    )}
                </div>

                {/* ── Right: Findings or Socratic ──────────────────── */}
                <div style={{ overflow: 'hidden', display: 'flex', flexDirection: 'column' }}>
                    <div style={{ flex: 1, overflowY: 'auto', padding: 16 }}>
                        {rightPanel === 'findings' ? (
                            report ? (
                                <FindingPanel report={report} />
                            ) : (
                                <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', height: '100%', color: 'var(--text-muted)', gap: 12 }}>
                                    <span style={{ fontSize: '3rem', opacity: 0.3 }}>🔍</span>
                                    <span style={{ fontSize: '0.875rem' }}>
                                        {isLoading ? 'Analiz yapılıyor...' : 'Kodu analiz et'}
                                    </span>
                                </div>
                            )
                        ) : (
                            <div style={{ height: '100%' }}>
                                <SocraticChat
                                    code={code}
                                    assignmentGoal={goal}
                                    studentLevel={level}
                                    language={language}
                                />
                            </div>
                        )}
                    </div>
                </div>
            </div >

            {/* 🎮 Gamification Overlay */}
            <BadgePopup result={gamResult} onClose={clearResult} />
        </>
    )
}
