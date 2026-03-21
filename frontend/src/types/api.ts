// API types — mirrors backend domain entities

export type Severity = 'critical' | 'high' | 'medium' | 'low' | 'info'
export type StudentLevel = 'beginner' | 'intermediate' | 'advanced'
export type FindingSource = 'static' | 'ai' | 'combined'
export type ConfidenceTier = 'high' | 'medium' | 'low' | 'filtered'

export interface CodeLocation {
    line: number
    column?: number
    end_line?: number
}

export interface QualityScore {
    overall: number
    maintainability: number
    complexity: number
    security: number
    readability: number
    ai_semantic: number
    grade: string
}

export interface ExecutionResult {
    success: boolean
    output: string
    error: string
    exit_code: number
    duration_ms: number
    timed_out: boolean
    language: string
}

export interface Bug {
    id: string
    severity: Severity
    location: CodeLocation
    title: string
    description: string
    educational_explanation: string
    fix_guidance: string
    learning_connection: string
    source: FindingSource
    confidence: number
    confidence_tier: ConfidenceTier
    evidence: string[]
}

export interface CodeSmell {
    id: string
    smell_type: string
    location: CodeLocation
    title: string
    description: string
    refactoring_hint: string
    source: FindingSource
    confidence: number
    confidence_tier: ConfidenceTier
}

export interface SecurityIssue {
    id: string
    severity: Severity
    location: CodeLocation
    title: string
    description: string
    vulnerability_simulation: string
    remediation: string
    source: FindingSource
    confidence: number
    confidence_tier: ConfidenceTier
}

export interface Suggestion {
    id: string
    category: string
    title: string
    description: string
    example: string
    source: FindingSource
    confidence: number
}

export interface TestSuggestion {
    test_name: string
    description: string
    edge_case: boolean
}

export interface FeedbackReport {
    submission_id: string
    quality_score: QualityScore
    bugs: Bug[]
    code_smells: CodeSmell[]
    security_issues: SecurityIssue[]
    suggestions: Suggestion[]
    test_suggestions: TestSuggestion[]
    ai_summary: string
    intent_analysis: string
    intent_gap: string
    total_findings: number
    visible_findings: number
    analysis_duration_ms: number
    ai_available: boolean
    refactored_code?: string
    execution_result?: ExecutionResult
}

export interface SubmitRequest {
    client_submission_id?: string
    code: string
    language?: string
    student_level?: StudentLevel
    assignment_goal?: string
    assignment_constraints?: string[]
    attempt_number?: number
}

export interface SubmitResponse {
    submission_id: string
    status: string
    report?: FeedbackReport
}

export interface SocraticRequest {
    code: string
    assignment_goal?: string
    student_level?: StudentLevel
    student_question: string
    language?: string
    conversation_history?: Array<{ role: 'user' | 'assistant'; content: string }>
}

export interface SocraticResponse {
    question: string
    hint_level: number
    ai_available: boolean
}

export interface AuthTokens {
    access_token: string
    refresh_token: string
    token_type: string
    user_id: string
    role: string
}

export interface ProgressEvent {
    status: 'processing' | 'completed' | 'failed' | 'timeout' | 'error'
    step?: string
    progress?: number
    score?: number
    error?: string
    message?: string
}
