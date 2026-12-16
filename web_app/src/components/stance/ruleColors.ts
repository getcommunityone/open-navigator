/**
 * The rental rules layer's colours (#3102), one per `palette_key` role of the `law_rule_type` seed, strictest darkest.
 * Browns to blue-greens, apart by lightness as well as hue, and none of the for/against/both or meetings colours, so a
 * rule never reads as a side residents took.
 */
export const RULE_COLORS: Record<string, string> = {
  strict: '#543005',
  limited: '#A6611A',
  partial: '#DFC27D',
  permit: '#5AA9B8',
  open: '#C7E5EA',
  unknown: '#D3D9DB',
}
export const ruleColor = (paletteKey: string): string => RULE_COLORS[paletteKey] ?? RULE_COLORS.unknown
