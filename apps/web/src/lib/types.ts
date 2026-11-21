export type Role = "estudiante" | "docente" | "admin";

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: Role;
}

export interface UserBrief {
  id: number;
  full_name: string;
  role: Role;
}

export interface Course {
  id: number;
  name: string;
  code: string;
  icon: string;
  color: string;
  teacher: UserBrief;
  progress: number | null;
}

export interface Attachment {
  id: number;
  filename: string;
  content_type: string;
  size_bytes: number;
}

export interface Conversation {
  id: number;
  title: string;
  is_group: boolean;
  subtitle: string | null;
  other_user: UserBrief | null;
  last_message: string | null;
  last_message_at: string | null;
  unread: number;
}

export interface Message {
  id: number;
  conversation_id: number;
  sender: UserBrief;
  body: string;
  attachment: Attachment | null;
  created_at: string;
}

export interface Announcement {
  id: number;
  title: string;
  body: string;
  important: boolean;
  pinned: boolean;
  event_at: string | null;
  created_at: string;
  author: UserBrief;
  course: Course | null;
  attachment: Attachment | null;
  read: boolean;
  saved: boolean;
}

export type ConsultationStatus = "abierta" | "en_revision" | "resuelta";

export interface Reply {
  id: number;
  body: string;
  created_at: string;
  author: UserBrief;
}

export interface Consultation {
  id: number;
  code: string;
  title: string;
  body: string;
  status: ConsultationStatus;
  is_public: boolean;
  created_at: string;
  updated_at: string;
  student: UserBrief;
  teacher: UserBrief | null;
  course: Course;
  attachment: Attachment | null;
  reply_count: number;
  replies?: Reply[];
}

export interface Slot {
  id: number;
  teacher_id: number;
  starts_at: string;
  ends_at: string;
  is_booked: boolean;
}

export type BookingStatus = "solicitada" | "aceptada" | "reprogramada" | "rechazada" | "cancelada";

export interface Booking {
  id: number;
  starts_at: string;
  ends_at: string;
  proposed_starts_at: string | null;
  modality: "en_linea" | "presencial";
  reason: string;
  status: BookingStatus;
  student: UserBrief;
  teacher: UserBrief;
  course: Course;
}

export interface Assignment {
  id: number;
  title: string;
  course: string;
  due_at: string;
  status: "pendiente" | "en_progreso" | "entregada" | "calificada" | null;
}

export interface Notification {
  id: number;
  kind: string;
  title: string;
  link: string;
  read_at: string | null;
  created_at: string;
}

export interface AgendaItem {
  id: number;
  title: string;
  subtitle: string;
  starts_at: string;
  ends_at: string;
  modality: string;
  status: string;
}

export interface StudentDashboard {
  role: "estudiante";
  stats: {
    cursos_activos: number;
    tareas_pendientes: number;
    promedio_general: number | null;
    proxima_tutoria: string | null;
  };
  agenda: AgendaItem[];
}

export interface TeacherDashboard {
  role: "docente" | "admin";
  stats: { cursos_a_cargo: number; estudiantes: number; por_calificar: number; consultas_abiertas: number };
  performance: { course: string; entregas: number; participacion: number }[];
  agenda: AgendaItem[];
}
