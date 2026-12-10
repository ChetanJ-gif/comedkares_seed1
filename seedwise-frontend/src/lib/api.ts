export type Seed = {
  id: string;
  common_name: string;
  scientific_name: string;
  category: string;
  germination_stage: string;
  germination_progress_pct: number;
  confidence_score: number;
  observed_visual_traits: string;
  soil_or_substrate_temp_c: string;
  moisture_and_soaking_tip: string;
  light_and_depth_tip: string;
  troubleshooting_tip: string;
  image_url: string;
};

export type Envelope<T> = { data: T; meta: Record<string, number | string>; error: null | { code: string; message: string } };
const base = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

export async function request<T>(path: string, init?: RequestInit): Promise<Envelope<T>> {
  const response = await fetch(`${base}${path}`, init);
  const body = (await response.json()) as Envelope<T>;
  if (!response.ok) throw new Error(body.error?.message ?? `Request failed (${response.status}).`);
  return body;
}
