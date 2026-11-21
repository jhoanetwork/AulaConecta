import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Outlet, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import Layout from "./components/Layout";
import { Card, PageHeader, Spinner } from "./components/ui";
import { AuthProvider, useAuth } from "./lib/auth";
import AIPanel from "./pages/AIPanel";
import Announcements from "./pages/Announcements";
import Consultations from "./pages/Consultations";
import Dashboard, { CoursesPage } from "./pages/Dashboard";
import Login from "./pages/Login";
import Messages from "./pages/Messages";
import Tutoring from "./pages/Tutoring";
import "./index.css";

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
});

function RequireAuth() {
  const { user, loading } = useAuth();
  if (loading) return <Spinner />;
  return user ? <Outlet /> : <Navigate to="/login" replace />;
}

function Simple({ title, text }: { title: string; text: string }) {
  return (
    <>
      <PageHeader title={title} />
      <Card className="p-6 text-slate-600">{text}</Card>
    </>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route element={<RequireAuth />}>
              <Route element={<Layout />}>
                <Route index element={<Dashboard />} />
                <Route path="cursos" element={<CoursesPage />} />
                <Route path="mensajeria" element={<Messages />} />
                <Route path="anuncios" element={<Announcements />} />
                <Route path="consultas" element={<Consultations />} />
                <Route path="tutorias" element={<Tutoring />} />
                <Route path="ia" element={<AIPanel />} />
                <Route path="ayuda" element={<Simple title="Ayuda" text="¿Tienes problemas con la plataforma? Escribe a soporte@aulaconecta.edu.co o pregunta a tu docente por Mensajería." />} />
                <Route path="configuracion" element={<Simple title="Configuración" text="Pronto podrás configurar tus notificaciones y tu perfil desde aquí." />} />
                <Route path="*" element={<Simple title="Página no encontrada" text="La página que buscas no existe." />} />
              </Route>
            </Route>
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  </StrictMode>,
);
