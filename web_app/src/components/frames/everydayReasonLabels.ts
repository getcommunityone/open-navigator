// Plain-words everyday labels for the 15 policy_frame.csv categories (#5958).
// Mirrors api/policy_frames.py and dbt_project/seeds/policy_frame.csv verbatim so
// readers never see academic codebook labels or the word "frame".

export const EVERYDAY_REASON_LABELS: Record<string, string> = {
  economic: 'Money and taxes',
  capacity_and_resources: 'Can we handle it?',
  morality: 'Right and wrong',
  fairness_and_equality: 'Fair to everyone?',
  legality_constitutionality_jurisprudence: 'Privacy, rights and the law',
  policy_prescription_and_evaluation: 'Does the plan work?',
  crime_and_punishment: 'Crime and policing',
  security_and_defense: 'Keeping us safe',
  health_and_safety: 'Health and safety',
  quality_of_life: 'Daily life and the neighbourhood',
  cultural_identity: 'Our history and way of life',
  public_opinion: 'What neighbours want',
  political: 'Politics and process',
  external_regulation_and_reputation: 'What others require of us',
  other: 'Something else',
}

export function everydayReasonLabel(
  frameId?: string | null,
  fallback?: string | null,
): string | null {
  if (frameId && frameId in EVERYDAY_REASON_LABELS) {
    return EVERYDAY_REASON_LABELS[frameId]
  }
  return fallback ?? null
}
