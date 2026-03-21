import axios from 'axios'

const API_BASE_URL = "http://localhost:8000/api"

const apiClient = axios.create({
    baseURL: API_BASE_URL,
    headers: { 'Content-Type': 'application/json' },
})

export interface WorkspaceFile {
    name: string
    path: string
    type: 'file' | 'directory'
}

export const workspaceApi = {
    async createWorkspace(): Promise<{ workspace_id: string }> {
        const { data } = await apiClient.post('/v1/workspaces')
        return data
    },

    async listFiles(workspaceId: string): Promise<{ files: WorkspaceFile[] }> {
        const { data } = await apiClient.get(`/v1/workspaces/${workspaceId}/files`)
        return data
    },

    async readFile(workspaceId: string, filepath: string): Promise<{ content: string }> {
        const { data } = await apiClient.get(`/v1/workspaces/${workspaceId}/file`, {
            params: { filepath }
        })
        return data
    },

    async writeFile(workspaceId: string, filepath: string, content: string): Promise<void> {
        await apiClient.put(`/v1/workspaces/${workspaceId}/file`, {
            filepath,
            content
        })
    },

    async deleteFile(workspaceId: string, filepath: string): Promise<void> {
        await apiClient.delete(`/v1/workspaces/${workspaceId}/file`, {
            data: { filepath }
        })
    }
}
