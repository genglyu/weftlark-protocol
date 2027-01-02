import Std

namespace Weftlark.Deliberation

-- Independent paths from the same handback instant, all in one clock.
structure Window where
  reply : Nat
  effect : Nat
  toEffect : Nat
  completion : Nat
  toCompletion : Nat
  fallback : Nat
  toFallback : Nat

def cut (w : Window) : Nat :=
  min w.reply (min (w.effect - w.toEffect)
    (min (w.completion - w.toCompletion) (w.fallback - w.toFallback)))

def fits (w : Window) (start slice : Nat) : Bool :=
  decide (0 < slice ∧ start + slice ≤ cut w)

def valid (w : Window) (start slice t : Nat) : Bool :=
  decide (start ≤ t ∧ t < start + slice ∧ t < cut w)

-- The first attempt whose complete reservation fits. None means unbounded.
def choose (w : Window) (start : Nat) : List (Option Nat) → Option Nat
  | [] => none
  | none :: rest => choose w start rest
  | some d :: rest => if fits w start d then some d else choose w start rest

theorem cut_iff (w : Window) (t : Nat) :
    t < cut w ↔ t < w.reply ∧ t + w.toEffect < w.effect ∧
      t + w.toCompletion < w.completion ∧ t + w.toFallback < w.fallback := by
  unfold cut
  omega

theorem entire_slice (w : Window) (start slice : Nat) :
    fits w start slice = true ↔ 0 < slice ∧
      ∀ t, start ≤ t → t < start + slice →
        t < w.reply ∧ t + w.toEffect < w.effect ∧
        t + w.toCompletion < w.completion ∧ t + w.toFallback < w.fallback := by
  simp only [fits, decide_eq_true_eq, ← cut_iff]
  constructor
  · exact fun ⟨pos, h⟩ => ⟨pos, fun _ _ endLt => Nat.lt_of_lt_of_le endLt h⟩
  · rintro ⟨pos, h⟩
    have := h (start + slice - 1) (by omega) (by omega)
    omega

theorem no_extension (w : Window) (start slice t : Nat)
    (ok : valid w start slice t = true) :
    start ≤ t ∧ t < start + slice ∧ t < w.reply ∧ t + w.toEffect < w.effect ∧
      t + w.toCompletion < w.completion ∧ t + w.toFallback < w.fallback := by
  simpa only [valid, decide_eq_true_eq, cut_iff] using ok

theorem first_fit (w : Window) (start d : Nat) (rest : List (Option Nat))
    (ok : fits w start d = true) :
    choose w start (some d :: rest) = some d := by
  simp [choose, ok]

example : choose ⟨100, 80, 20, 200, 130, 95, 25⟩ 10 [some 51, none, some 50, some 5]
    = some 50 := by decide

#print axioms cut_iff
#print axioms entire_slice
#print axioms no_extension
#print axioms first_fit
end Weftlark.Deliberation
