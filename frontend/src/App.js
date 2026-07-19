import React from 'react';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { AuthProvider } from '@/lib/auth';
import { Toaster } from '@/components/ui/sonner';
import '@/App.css';

import Landing from '@/pages/Landing';
import Login from '@/pages/Login';
import Signup from '@/pages/Signup';
import Dashboard from '@/pages/Dashboard';
import Courses from '@/pages/Courses';
import CourseDetail from '@/pages/CourseDetail';
import LessonPlayer from '@/pages/LessonPlayer';
import Flashcards from '@/pages/Flashcards';
import Practice from '@/pages/Practice';
import PracticeRoom from '@/pages/PracticeRoom';
import PrivateClasses from '@/pages/PrivateClasses';
import AIPartner from '@/pages/AIPartner';
import TeacherDashboard from '@/pages/TeacherDashboard';
import CourseBuilder from '@/pages/CourseBuilder';
import CourseEditor from '@/pages/CourseEditor';
import ScormPlayer from '@/pages/ScormPlayer';
import Profile from '@/pages/Profile';
import PaymentSuccess from '@/pages/PaymentSuccess';
import PaymentCancel from '@/pages/PaymentCancel';
import Protected from '@/components/app/Protected';

export default function App() {
  return (
    <div className="App">
      <BrowserRouter>
        <AuthProvider>
          <Routes>
            <Route path="/" element={<Landing />} />
            <Route path="/login" element={<Login />} />
            <Route path="/signup" element={<Signup />} />

            <Route path="/dashboard" element={<Protected><Dashboard /></Protected>} />
            <Route path="/courses" element={<Protected><Courses /></Protected>} />
            <Route path="/courses/:id" element={<Protected><CourseDetail /></Protected>} />
            <Route path="/courses/:id/scorm" element={<Protected><ScormPlayer /></Protected>} />
            <Route path="/courses/:id/lessons/:lessonId" element={<Protected><LessonPlayer /></Protected>} />
            <Route path="/flashcards" element={<Protected><Flashcards /></Protected>} />
            <Route path="/practice" element={<Protected><Practice /></Protected>} />
            <Route path="/practice/:roomId" element={<Protected><PracticeRoom /></Protected>} />
            <Route path="/private-classes" element={<Protected><PrivateClasses /></Protected>} />
            <Route path="/ai-partner" element={<Protected><AIPartner /></Protected>} />
            <Route path="/profile" element={<Protected><Profile /></Protected>} />
            <Route path="/payment/success" element={<Protected><PaymentSuccess /></Protected>} />
            <Route path="/payment/cancel" element={<Protected><PaymentCancel /></Protected>} />

            <Route path="/teacher" element={<Protected roles={['teacher']}><TeacherDashboard /></Protected>} />
            <Route path="/teacher/course-builder" element={<Protected roles={['teacher']}><CourseBuilder /></Protected>} />
            <Route path="/teacher/courses/:id/edit" element={<Protected roles={['teacher']}><CourseEditor /></Protected>} />
          </Routes>
          <Toaster position="top-right" richColors />
        </AuthProvider>
      </BrowserRouter>
    </div>
  );
}
