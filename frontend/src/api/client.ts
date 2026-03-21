// Typed Axios API client — all API calls go through here

import axios, { type AxiosInstance } from 'axios'
import type {
    AuthTokens,
    FeedbackReport,
    SocraticRequest,
    SocraticResponse,
    SubmitRequest,
    SubmitResponse,
} from '@/types/api'

const BASE_URL = "http://localhost:8000/api/v1"


class APIClient {
    private http: AxiosInstance

    constructor() {
        this.http = axios.create({
            baseURL: BASE_URL,
            headers: { 'Content-Type': 'application/json' },
            timeout: 60_000,
        })

        // Attach token on every request
        this.http.interceptors.request.use((config) => {
            const token = localStorage.getItem('access_token')
            if (token) {
                config.headers.Authorization = `Bearer ${token}`
            }
            return config
        })

        // Auto-logout on 401
        this.http.interceptors.response.use(
            (response) => response,
            (error) => {
                if (error.response?.status === 401) {
                    localStorage.removeItem('access_token')
                    localStorage.removeItem('refresh_token')
                    window.location.href = '/login'
                }
                return Promise.reject(error)
            }
        )
    }

    // ── Auth ──────────────────────────────────────────────────────

    async register(email: string, username: string, password: string, role = 'student'): Promise<AuthTokens> {
        const { data } = await this.http.post<AuthTokens>('/auth/register', { email, username, password, role })
        this._saveTokens(data)
        return data
    }

    async login(email: string, password: string): Promise<AuthTokens> {
        const { data } = await this.http.post<AuthTokens>('/auth/login', { email, password })
        this._saveTokens(data)
        return data
    }

    async refresh(): Promise<AuthTokens> {
        const refresh_token = localStorage.getItem('refresh_token') ?? ''
        const { data } = await this.http.post<AuthTokens>('/auth/refresh', { refresh_token })
        this._saveTokens(data)
        return data
    }

    // ── Submissions ───────────────────────────────────────────────

    async submitCode(payload: SubmitRequest): Promise<SubmitResponse> {
        const { data } = await this.http.post<SubmitResponse>('/submissions', payload)
        return data
    }

    async getReport(submissionId: string): Promise<FeedbackReport> {
        const { data } = await this.http.get<FeedbackReport>(`/submissions/${submissionId}/report`)
        return data
    }

    // ── Socratic ──────────────────────────────────────────────────

    async askSocratic(payload: SocraticRequest): Promise<SocraticResponse> {
        const { data } = await this.http.post<SocraticResponse>('/socratic/ask', payload)
        return data
    }

    // ── WebSocket ─────────────────────────────────────────────────

    connectToProgress(submissionId: string): WebSocket {
        const wsBase = window.location.origin.replace('http', 'ws')
        const url = `${wsBase}/api/v1/ws/progress/${submissionId}`
        return new WebSocket(url)
    }

    // ── Health ────────────────────────────────────────────────────

    async health(): Promise<{ status: string }> {
        const { data } = await this.http.get('/health')
        return data
    }

    // ── Private ───────────────────────────────────────────────────

    private _saveTokens(tokens: AuthTokens) {
        localStorage.setItem('access_token', tokens.access_token)
        localStorage.setItem('refresh_token', tokens.refresh_token)
        localStorage.setItem('user_id', tokens.user_id)
        localStorage.setItem('user_role', tokens.role)
    }
}

export const api = new APIClient()
