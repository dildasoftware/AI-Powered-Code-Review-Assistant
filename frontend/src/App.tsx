import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import ReviewPage from '@/pages/ReviewPage'
import LoginPage from '@/pages/LoginPage'
import TeacherPage from '@/pages/TeacherPage'
import HistoryPage from '@/pages/HistoryPage'
import Navbar from '@/components/Navbar'

function App() {
    return (
        <BrowserRouter>
            <Navbar />
            <Routes>
                <Route path="/" element={<ReviewPage />} />
                <Route path="/teacher" element={<TeacherPage />} />
                <Route path="/history" element={<HistoryPage />} />
                <Route path="/login" element={<LoginPage />} />
                <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
        </BrowserRouter>
    )
}
export default App

