// What the customer chooses between in each meal. This mirrors backend/tracking/recipes.py:
// if a recipe changes there, change it here too.
export const FLEXIBLE: Record<string, { type: string; total: number }> = {
  SHAKE: { type: 'FORMULA_1', total: 3 },
  AFRESH: { type: 'AFRESH', total: 2 },
}