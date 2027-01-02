import Std

namespace Weftlark.Hypothesis

-- One previously fixed program. Each row is one still possible case.
inductive Grade where
  | pass | fail | unknown
  deriving DecidableEq

structure Claim where
  scope : Grade
  fit : Grade
  prediction : Grade
  answer : Grade

def Eligible (c : Claim) : Prop :=
  c.scope = .pass ∧ c.fit = .pass ∧ c.prediction = .pass

def witness (g : Grade) (m : Claim) : Bool :=
  decide (m.scope = .pass ∧ m.fit = .pass ∧ m.prediction = .pass ∧ m.answer = g)

def supports (closed : Bool) (live : List (List Claim)) : Bool :=
  closed && !live.isEmpty &&
    live.all (fun row => row.any (witness .pass) && !(row.any (witness .fail)))

theorem supported_iff (closed : Bool) (live : List (List Claim)) :
    supports closed live = true ↔
      closed = true ∧ live ≠ [] ∧ ∀ row ∈ live,
        (∃ m ∈ row, Eligible m ∧ m.answer = .pass) ∧
        ¬ (∃ m ∈ row, Eligible m ∧ m.answer = .fail) := by
  simp [supports, witness, Eligible, and_assoc]

-- This requires the same claims, coverage and question after removing cases.
theorem retained {live rest : List (List Claim)}
    (ok : supports true live = true) (subset : rest ⊆ live) (nonempty : rest ≠ []) :
    supports true rest = true := by
  exact (supported_iff _ _).mpr ⟨rfl, nonempty, fun row h =>
    ((supported_iff _ _).mp ok).2.2 row (subset h)⟩

-- Physical soundness of each eligible witness on the actual case is a premise.
theorem conditional {closed : Bool} {live : List (List Claim)} {actual : List Claim}
    {goal : Prop} (ok : supports closed live = true) (member : actual ∈ live)
    (sound : ∀ m ∈ actual, Eligible m → m.answer = .pass → goal) : goal := by
  obtain ⟨m, h, qual, yes⟩ := (((supported_iff _ _).mp ok).2.2 actual member).1
  exact sound m h qual yes

#print axioms supported_iff
#print axioms retained
#print axioms conditional
end Weftlark.Hypothesis
