import React, { useState } from 'react'
import { workspaceApi, WorkspaceFile } from '@/api/workspace'

interface FileExplorerProps {
    files: WorkspaceFile[]
    activeFile: string | null
    onFileSelect: (path: string) => void
    onCreateFile: (name: string) => void
    onDeleteFile: (path: string) => void
}

export default function FileExplorer({
    files,
    activeFile,
    onFileSelect,
    onCreateFile,
    onDeleteFile
}: FileExplorerProps) {
    const [newFileName, setNewFileName] = useState('')
    const [isCreating, setIsCreating] = useState(false)

    const handleCreate = (e: React.FormEvent) => {
        e.preventDefault()
        if (newFileName.trim()) {
            onCreateFile(newFileName.trim())
            setNewFileName('')
            setIsCreating(false)
        }
    }

    return (
        <div style={{
            width: '240px',
            background: 'var(--bg)',
            borderRight: '1px solid var(--border)',
            display: 'flex',
            flexDirection: 'column',
            fontFamily: 'Inter, sans-serif'
        }}>
            <div style={{
                padding: '12px 16px',
                fontSize: '0.75rem',
                fontWeight: 600,
                color: 'var(--text-muted)',
                textTransform: 'uppercase',
                letterSpacing: '0.05em',
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                borderBottom: '1px solid rgba(255,255,255,0.05)'
            }}>
                <span>EXPLORER</span>
                <button
                    onClick={() => setIsCreating(true)}
                    style={{ background: 'none', border: 'none', color: 'var(--text-muted)', cursor: 'pointer', fontSize: '1.2rem', lineHeight: 1 }}
                    title="New File"
                >
                    +
                </button>
            </div>

            <div style={{ flex: 1, overflowY: 'auto', padding: '8px 0' }}>
                {isCreating && (
                    <form onSubmit={handleCreate} style={{ padding: '4px 16px' }}>
                        <input
                            autoFocus
                            value={newFileName}
                            onChange={e => setNewFileName(e.target.value)}
                            onBlur={() => setIsCreating(false)}
                            placeholder="Dosya adı..."
                            style={{
                                width: '100%',
                                background: 'rgba(255,255,255,0.05)',
                                border: '1px solid var(--primary)',
                                color: '#fff',
                                padding: '4px 8px',
                                fontSize: '0.85rem',
                                borderRadius: '4px',
                                outline: 'none'
                            }}
                        />
                    </form>
                )}

                {files.length === 0 && !isCreating && (
                    <div style={{ padding: '16px', fontSize: '0.85rem', color: 'var(--text-muted)', fontStyle: 'italic', textAlign: 'center' }}>
                        Boş çalışma alanı.
                    </div>
                )}

                {files.map(file => {
                    const isActive = activeFile === file.path
                    return (
                        <div
                            key={file.path}
                            className={`group ${isActive ? 'active' : ''}`}
                            style={{
                                padding: '6px 16px',
                                fontSize: '0.85rem',
                                color: isActive ? '#fff' : 'var(--text-secondary)',
                                background: isActive ? 'var(--primary-dark)' : 'transparent',
                                cursor: 'pointer',
                                display: 'flex',
                                justifyContent: 'space-between',
                                alignItems: 'center',
                            }}
                            onClick={() => onFileSelect(file.path)}
                        >
                            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                                <span style={{ color: isActive ? 'var(--primary)' : 'var(--text-muted)' }}>📄</span>
                                {file.name}
                            </div>
                            
                            <button
                                onClick={(e) => {
                                    e.stopPropagation();
                                    if(confirm(`Silmek istediğine emin misin: ${file.name}?`)) {
                                        onDeleteFile(file.path);
                                    }
                                }}
                                style={{
                                    background: 'none',
                                    border: 'none',
                                    color: 'var(--error)',
                                    cursor: 'pointer',
                                    opacity: isActive ? 1 : 0.2, // always slightly visible, full on active or hover via CSS
                                }}
                                title="Sil"
                            >
                                ✕
                            </button>
                        </div>
                    )
                })}
            </div>
        </div>
    )
}
