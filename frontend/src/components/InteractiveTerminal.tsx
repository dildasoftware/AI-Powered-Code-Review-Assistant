import React, { useEffect, useRef } from 'react';
import { Terminal } from '@xterm/xterm';
import { FitAddon } from '@xterm/addon-fit';
import '@xterm/xterm/css/xterm.css';

interface InteractiveTerminalProps {
    workspaceId: string;
    onClose?: () => void;
    initCommand?: string;
}

export default function InteractiveTerminal({ workspaceId, onClose, initCommand }: InteractiveTerminalProps) {
    const terminalRef = useRef<HTMLDivElement>(null);
    const wsRef = useRef<WebSocket | null>(null);
    const fitAddonRef = useRef<FitAddon | null>(null);

    useEffect(() => {
        if (!terminalRef.current || !workspaceId) return;

        // 1. Initialize xterm.js
        const term = new Terminal({
            cursorBlink: true,
            theme: {
                background: '#05050f',
                foreground: '#a7f3d0',
                cursor: '#ffffff',
            },
            fontFamily: 'JetBrains Mono, Fira Code, monospace',
            fontSize: 13,
            lineHeight: 1.2,
        });
        const fitAddon = new FitAddon();
        fitAddonRef.current = fitAddon;
        term.loadAddon(fitAddon);
        
        term.open(terminalRef.current);
        fitAddon.fit();

        term.writeln('\x1b[36m[*] Bağlantı kuruluyor... \x1b[0m');

        // 2. Connect to WebSocket
        const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        // Assume backend is on port 8000 for local dev
        const wsUrl = `${wsProtocol}//localhost:8000/api/v1/terminal/${workspaceId}`;
        
        const ws = new WebSocket(wsUrl);
        wsRef.current = ws;

        ws.onopen = () => {
            term.writeln('\x1b[32m[+] Sandbox Container Terminali (Docker)\x1b[0m');
            if (initCommand) {
                setTimeout(() => {
                    if (ws.readyState === WebSocket.OPEN) {
                        ws.send(initCommand + '\r');
                    }
                }, 400); // Give shell time to initialize
            }
        };

        ws.onmessage = (event) => {
            // Write incoming data from docker tty to xterm
            term.write(event.data);
        };

        ws.onerror = () => {
             term.writeln('\r\n\x1b[31m[-] Bağlantı hatası.\x1b[0m');
        };

        ws.onclose = () => {
            term.writeln('\r\n\x1b[33m[-] Sunucu bağlantısı koptu.\x1b[0m');
        };

        // 3. Send keystrokes from xterm to WebSocket
        term.onData((data: string) => {
            if (ws.readyState === WebSocket.OPEN) {
                ws.send(data);
            }
        });

        const handleResize = () => fitAddon.fit();
        window.addEventListener('resize', handleResize);

        // Cleanup
        return () => {
            window.removeEventListener('resize', handleResize);
            if (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING) {
                ws.close();
            }
            term.dispose();
        };
    }, [workspaceId, initCommand]);

    return (
        <div style={{
            height: '240px',
            background: '#05050f',
            borderTop: '1px solid var(--border)',
            display: 'flex',
            flexDirection: 'column',
            animation: 'slideUp 0.3s ease-out'
        }}>
            {/* Header */}
            <div style={{
                padding: '6px 12px',
                background: 'rgba(255,255,255,0.03)',
                borderBottom: '1px solid rgba(255,255,255,0.05)',
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center'
            }}>
                <div style={{ fontSize: '0.7rem', fontWeight: 600, color: 'var(--text-accent)', display: 'flex', alignItems: 'center', gap: 6 }}>
                    <span style={{ fontSize: '1rem' }}>💬</span> INTERACTIVE TERMINAL
                </div>
                {onClose && (
                    <button onClick={onClose} style={{ background: 'none', border: 'none', color: 'var(--text-muted)', cursor: 'pointer', fontSize: '14px' }}>✕</button>
                )}
            </div>
            
            {/* Xterm Container */}
            <div 
                ref={terminalRef} 
                style={{ flex: 1, overflow: 'hidden', padding: '12px' }}
            />
        </div>
    );
}
