export interface User {
  id: number;
  name: string;
  email: string;
  role: "student" | "staff" | "admin";
  is_verified?: boolean;
  created_at: string;
}

export interface LostFoundItem {
  id: number;
  item_type: "lost" | "found";
  user_id: number | null;
  item_name: string;
  category: string;
  description: string;
  image_url: string;
  visual_summary?: string;
  dominant_colors?: string[];
  visual_tags?: string[];
  analysis_mode?: string;
  date: string;
  location: string;
  location_id?: string;
  status: "open" | "matched" | "recovered" | "removed";
  created_at: string;
  contact_detail?: string;
}

export interface MatchPair {
  id: number;
  confidence_score: number;
  image_score: number;
  text_score: number;
  location_score?: number;
  time_score?: number;
  location_time_score: number;
  reasons: string[];
  status: "pending" | "claimed" | "dismissed" | "verified";
  created_at: string;
  lost_item: LostFoundItem;
  found_item: LostFoundItem;
}

export interface RecoveryRecord {
  id: number;
  claim_id: number;
  lost_item_id: number;
  found_item_id: number;
  claimant_user_id: number;
  finder_user_id: number | null;
  recovery_code: string;
  status: "scheduled" | "handed_over" | "completed";
  handover_notes: string;
  completed_at: string | null;
  created_at: string;
  coordination_contact?: string;
}

export interface OwnershipClaim {
  id: number;
  match_id: number;
  claimant_user_id: number;
  claimant_name: string;
  questions: { id: string; question: string }[];
  answers: { id: string; question: string; answer: string }[];
  ai_review_notes: string;
  status: "pending" | "approved" | "rejected";
  reviewed_at: string | null;
  created_at: string;
  can_review: boolean;
  lost_item: LostFoundItem | null;
  found_item: LostFoundItem | null;
  recovery: RecoveryRecord | null;
}

export interface CampusBuilding {
  id: string;
  name: string;
  zone: string;
  aliases: string[];
  x: number;
  y: number;
  lost_count?: number;
  found_count?: number;
  items?: {
    id: number;
    item_name: string;
    category: string;
    status: string;
    item_type: "lost" | "found";
  }[];
}

export interface AnalyticsSummary {
  summary: {
    total_lost: number;
    total_found: number;
    total_reports: number;
    potential_matches: number;
    pending_claims: number;
    approved_claims: number;
    completed_recoveries: number;
    recovery_rate_pct: number;
  };
  by_category: { category: string; lost: number; found: number }[];
  by_location: { location: string; lost: number; found: number }[];
  match_confidence_buckets: { range: string; count: number }[];
  recent_trend: { date: string; lost: number; found: number }[];
}

export interface ChatbotResponse {
  reply: string;
  items: {
    id: number;
    item_type: "lost" | "found";
    item_name: string;
    category: string;
    location: string;
    date: string;
    status: string;
    image_url: string;
  }[];
  suggested_action: { label: string; path: string } | null;
}
