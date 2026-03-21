import { useState, useEffect } from 'react';

export interface ProgressState {
    status: 'idle' | 'running' | 'completed' | 'failed';
    step: string;
    progress: number;
}

export function useAnalysisProgress(submissionId: string | null) {
    const [progressState, setProgressState] = useState<ProgressState>({
        status: 'idle',
        step: '',
        progress: 0,
    });

    // Export a manual override for the 'completed' state after HTTP req finishes
    const setCompleted = () => {
        setProgressState({
            status: 'completed',
            step: 'Kapsamlı Rapor Hazır!',
            progress: 100,
        });
    };

    useEffect(() => {
        if (!submissionId) {
            setProgressState({ status: 'idle', step: '', progress: 0 });
            return;
        }

        let ws: WebSocket;
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';

        // We use relative path or Vite env if available for socket URL
        const host = import.meta.env.VITE_API_URL
            ? new URL(import.meta.env.VITE_API_URL).host
            : window.location.host;

        // Vite Dev Server usually proxies /api. If not, fallback to hardcoded backend port 8000
        // But since it's a proxy setup in Vite, let's use standard host
        const wsUrl = import.meta.env.VITE_API_URL
            ? `${protocol}//${host}/api/v1/ws/progress/${submissionId}`
            : `ws://localhost:8000/api/v1/ws/progress/${submissionId}`;

        ws = new WebSocket(wsUrl);

        ws.onopen = () => {
            setProgressState({ status: 'running', step: 'Analiz başlatılıyor...', progress: 5 });
        };

        ws.onmessage = (event) => {
            try {
                const data = JSON.parse(event.data);
                if (data.step && typeof data.progress === 'number') {
                    setProgressState({
                        status: data.progress >= 100 ? 'completed' : 'running',
                        step: data.step,
                        progress: data.progress,
                    });
                }
            } catch (e) {
                console.error("Progress WS Parse error", e);
            }
        };

        ws.onerror = (error) => {
            console.error("WS error:", error);
        };

        return () => {
            if (ws) ws.close();
        };
    }, [submissionId]);

    return { wsProgress: progressState, setCompleted };
}
