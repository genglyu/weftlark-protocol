import Std

/-!
Weftlark 0.2 section 6. This projection resets at a new grant. It records
accepted facts, with explicit final evidence and grading guards.
-/
namespace Weftlark.Evidence

inductive Grade where
  | pass | fail | unknown
  deriving DecidableEq

inductive Result where
  | unknown | success | failure
  deriving DecidableEq

structure Book where
  lastEnd : Nat := 0     -- positive exactly after a dispatch
  proof : Nat := 0
  lower : Nat := 0
  exited : Bool := false
  barrier : Nat := 0
  cut : Nat := 0         -- latest proof when the barrier was processed
  finished : Bool := false
  result : Result := .unknown

inductive Fact where
  | dispatch (stop : Nat)
  | ack
  | effect (id lower : Nat) (exited : Bool)
  | barrier (time : Nat) (originallyFinished : Bool)
  | verify (id now : Nat) (target constraints history : Grade)
  | violation
  | exit
  deriving DecidableEq

/-- Common to verification and exit. Time alone cannot order equal timestamps. -/
def Final (b : Book) (id now ttl : Nat) : Prop :=
  id = b.proof ∧ b.cut < id ∧ max b.barrier b.lastEnd ≤ b.lower ∧
    b.lower ≤ now ∧ now < b.lower + ttl

def Eligible (b : Book) (id now ttl : Nat) : Prop :=
  b.finished = true ∧ 0 < b.lastEnd ∧ Final b id now ttl

instance (b : Book) (id now ttl : Nat) : Decidable (Eligible b id now ttl) := by
  unfold Eligible Final
  infer_instance

def assess (x y z : Grade) : Result :=
  if x = .fail ∨ y = .fail ∨ z = .fail then .failure
  else if x = .pass ∧ y = .pass ∧ z = .pass then .success
  else .unknown

def update (ttl : Nat) (b : Book) : Fact → Book
  | .dispatch stop => { b with lastEnd := stop }
  | .ack | .exit => b
  | .effect id lo exited =>
    if b.proof < id then { b with proof := id, lower := lo, exited := exited } else b
  | .barrier time normal =>
    { b with barrier := time, cut := b.proof, finished := normal }
  | .violation => { b with result := .failure }
  | .verify id now x y z =>
    if b.result = .unknown ∧ Eligible b id now ttl
    then { b with result := assess x y z } else b

/-- Optional Completion 1 projects one grade per required subject, including
missing evidence as unknown. A named, nonempty roster counts as covered. -/
def completion (covered allowEmpty : Bool) (items : List Grade) : Grade :=
  if .fail ∈ items then .fail
  else if covered = false then .unknown
  else if items = [] ∧ allowEmpty = false then .fail
  else if .unknown ∈ items then .unknown
  else .pass

/-- Conditional on a covering model and a faithful list of the remaining
explanations. Empty indicates a conflict, projected to unknown. -/
def consensus : List Grade → Grade
  | [] => .unknown
  | g :: rest => if rest.all (fun h => decide (h = g)) then g else .unknown

/-- Finite causal feedback, newest observations first. Hidden state may include
a clock and a fixed disturbance stream. The last observation needs no action. -/
def history {S O A : Type} (read : S → O) (step : S → A → S)
    (policy : List O → A) : Nat → S → List O → List O
  | 0, s, seen => read s :: seen
  | n + 1, s, seen =>
    let h := read s :: seen
    history read step policy n (step s (policy h)) h

/- Reconsideration 1 projects only validated events for one receiver and scope.
An unfunded offer, like a peer hint, leaves the balance unchanged. -/
inductive Review where
  | consider | peer | reset | localFlat

def reviewStep (limit credits : Nat) : Review → Nat × Nat
  | .consider => if credits = 0 then (0, 0) else (credits - 1, 1)
  | .peer => (credits, 0)
  | .reset => (0, 0)
  | .localFlat => (limit, 0)

def deferrals (limit credits : Nat) : List Review → Nat
  | [] => 0
  | x :: xs =>
    let step := reviewStep limit credits x
    step.2 + deferrals limit step.1 xs

theorem bounded_deferral (k n : Nat) (xs : List Review) (noneNew : Review.localFlat ∉ xs) :
    deferrals k n xs ≤ n := by
  induction xs generalizing n with
  | nil => simp [deferrals]
  | cons x xs ih =>
    simp only [List.mem_cons, not_or] at noneNew
    cases x with
    | localFlat => exact (noneNew.1 rfl).elim
    | peer => simpa [deferrals, reviewStep] using ih n noneNew.2
    | reset => simpa [deferrals, reviewStep] using Nat.le_trans (ih 0 noneNew.2) (Nat.zero_le n)
    | consider =>
      cases n with
      | zero => simpa [deferrals, reviewStep] using ih 0 noneNew.2
      | succ m =>
        have bound := ih m noneNew.2
        simp [deferrals, reviewStep]
        omega

/- Equal sensor outputs and closure under each common input suffice, even
when the next input is chosen from the entire available observation history. -/
theorem feedback_equivalence {S O A : Type} (read : S → O) (step : S → A → S)
    (policy : List O → A) (R : S → S → Prop)
    (same : ∀ x y, R x y → read x = read y)
    (closed : ∀ x y a, R x y → R (step x a) (step y a))
    (n : Nat) (x y : S) (seen : List O) (related : R x y) :
    history read step policy n x seen = history read step policy n y seen := by
  induction n generalizing x y seen with
  | zero => simp only [history, same x y related]
  | succ n ih =>
    simp only [history, same x y related]
    exact ih _ _ _ (closed x y _ related)

theorem consensus_exact (items : List Grade) (g : Grade) (known : g ≠ .unknown) :
    consensus items = g ↔ items ≠ [] ∧ ∀ h ∈ items, h = g := by
  cases items with
  | nil => simp [consensus, Ne.symm known]
  | cons x xs =>
    simp only [consensus, List.all_eq_true, decide_eq_true_eq]
    constructor
    · intro eq
      split at eq
      · rename_i same
        exact ⟨by simp, by
          intro h mem
          rcases List.mem_cons.mp mem with rfl | tail
          · exact eq
          · exact (same h tail).trans eq⟩
      · exact False.elim (known eq.symm)
    · rintro ⟨_, all⟩
      have head := all x (by simp)
      have tail : ∀ h ∈ xs, h = x := fun h mem =>
        (all h (List.mem_cons_of_mem x mem)).trans head.symm
      rw [if_pos tail, head]

/-- Adding constraints can preserve a definite result or expose a conflict.
The nonempty subset premise excludes that conflict. -/
theorem refinement (old fresh : List Grade) (g : Grade) (known : g ≠ .unknown)
    (was : consensus old = g) (possible : fresh ≠ [])
    (subset : ∀ h ∈ fresh, h ∈ old) : consensus fresh = g := by
  have all := ((consensus_exact old g known).mp was).2
  exact (consensus_exact fresh g known).mpr
    ⟨possible, fun h mem => all h (subset h mem)⟩

theorem completion_pass (covered allowEmpty : Bool) (items : List Grade) :
    completion covered allowEmpty items = .pass ↔
      covered = true ∧ (items ≠ [] ∨ allowEmpty = true) ∧
      ∀ g ∈ items, g = .pass := by
  have grades : (∀ g ∈ items, g = .pass) ↔
      Grade.fail ∉ items ∧ Grade.unknown ∉ items := by
    constructor
    · intro h
      constructor
      · intro hf
        cases h .fail hf
      · intro hu
        cases h .unknown hu
    · intro h g hg
      cases g with
      | pass => rfl
      | fail => exact False.elim (h.1 hg)
      | unknown => exact False.elim (h.2 hg)
  rw [grades]
  unfold completion
  grind

theorem completion_failure (covered allowEmpty : Bool) (items : List Grade) :
    completion covered allowEmpty items = .fail ↔
      Grade.fail ∈ items ∨ (covered = true ∧ items = [] ∧ allowEmpty = false) := by
  unfold completion
  grind

private theorem preserve_failure {ttl b} (failed : b.result = .failure) (xs : List Fact) :
    (xs.foldl (update ttl) b).result = .failure := by
  induction xs generalizing b with
  | nil => exact failed
  | cons e _ ih =>
    apply ih
    cases e <;> simp [update, failed] <;> split <;> simp [failed]

/-- A confirmed violation anywhere dominates every later assessment. -/
theorem failure_sticks (ttl : Nat) (b : Book) (pre post : List Fact) :
    ((pre ++ .violation :: post).foldl (update ttl) b).result = .failure := by
  rw [List.foldl_append, List.foldl_cons]
  exact preserve_failure rfl post

theorem first_success {ttl b e}
    (before : b.result ≠ .success) (after : (update ttl b e).result = .success) :
    ∃ id now, e = .verify id now .pass .pass .pass ∧ Eligible b id now ttl := by
  cases e with
  | verify id now x y z =>
    simp only [update] at after
    split at after
    · rename_i guard
      refine ⟨id, now, ?_, guard.2⟩
      simp only [assess] at after
      split at after <;> grind
    · contradiction
  | effect => simp only [update] at after; split at after <;> contradiction
  | _ => simp [update, before] at after

private theorem find_verify {ttl b} (start : b.result ≠ .success) (xs : List Fact)
    (won : (xs.foldl (update ttl) b).result = .success) :
    ∃ pre post id now, xs = pre ++ .verify id now .pass .pass .pass :: post ∧
      Eligible (pre.foldl (update ttl) b) id now ttl := by
  induction xs generalizing b with
  | nil => exact (start won).elim
  | cons e es ih =>
    by_cases h : (update ttl b e).result = .success
    · obtain ⟨id, now, rfl, good⟩ := first_success start h
      exact ⟨[], es, id, now, rfl, good⟩
    · obtain ⟨pre, post, id, now, rfl, good⟩ := ih h won
      exact ⟨e :: pre, post, id, now, rfl, good⟩

/-- Look at the ledger immediately before the winning check. This statement
spells out the obligations independently of the executable guard. -/
theorem success_origin {ttl b} (start : b.result ≠ .success) (xs : List Fact)
    (won : (xs.foldl (update ttl) b).result = .success) :
    ∃ pre post id now, xs = pre ++ .verify id now .pass .pass .pass :: post ∧
      let atCheck := pre.foldl (update ttl) b
      atCheck.finished = true ∧ 0 < atCheck.lastEnd ∧
      id = atCheck.proof ∧ atCheck.cut < id ∧
      atCheck.barrier ≤ atCheck.lower ∧ atCheck.lastEnd ≤ atCheck.lower ∧
      atCheck.lower ≤ now ∧ now < atCheck.lower + ttl := by
  obtain ⟨pre, post, id, now, eq, good⟩ := find_verify start xs won
  refine ⟨pre, post, id, now, eq, ?_⟩
  unfold Eligible Final at good
  grind

private theorem preserve_cut {ttl b} (cut : b.proof ≤ b.cut) (xs : List Fact)
    (noneNew : ∀ p l x, Fact.effect p l x ∉ xs) (id now : Nat) :
    ¬ Final (xs.foldl (update ttl) b) id now ttl := by
  suffices h : (xs.foldl (update ttl) b).proof ≤ (xs.foldl (update ttl) b).cut by
    unfold Final
    omega
  induction xs generalizing b with
  | nil => exact cut
  | cons e es ih =>
    apply ih
    · cases e with
      | effect p l x => exact (noneNew p l x (by simp)).elim
      | verify => simp only [update]; split <;> exact cut
      | _ => simp [update, cut]
    · exact fun p l x h => noneNew p l x (List.mem_cons_of_mem _ h)

/-- No number of acknowledgements, exits or checks after the barrier
can refresh a previous proof, including at the same timestamp. -/
theorem need_new_effect (ttl : Nat) (b : Book) (time : Nat) (normal : Bool) (xs : List Fact)
    (noneNew : ∀ p l x, Fact.effect p l x ∉ xs) (id now : Nat) :
    ¬ Final ((.barrier time normal :: xs).foldl (update ttl) b) id now ttl := by
  rw [List.foldl_cons]
  apply preserve_cut _ xs noneNew
  simp [update]

-- Same timestamps. Receiving the proof before the barrier cannot support success.
private def replay (xs : List Fact) : Result :=
  (xs.foldl (update 10) {}).result

example : replay [.dispatch 4, .effect 1 4 true, .barrier 4 true, .ack,
    .verify 1 4 .pass .pass .pass] = .unknown := by decide
example : replay [.dispatch 4, .barrier 4 true, .effect 1 4 false,
    .verify 1 4 .pass .pass .pass] = .success := by decide
example : replay [.dispatch 4, .barrier 4 true, .effect 1 4 true, .exit,
    .verify 1 4 .pass .pass .pass, .violation] = .failure := by decide

/-- One actual success and one actual failure produce exactly the same input.
Any fixed three-way grader that avoids both errors must abstain on both. -/
theorem indistinguishable {Obs : Type} (judge : Obs → Grade) {hit miss : Obs}
    (same : hit = miss) (noFalsePass : judge miss ≠ .pass)
    (noFalseFail : judge hit ≠ .fail) :
    judge hit = .unknown ∧ judge miss = .unknown := by
  subst miss
  cases h : judge hit <;> simp_all

#print axioms bounded_deferral
#print axioms feedback_equivalence
#print axioms consensus_exact
#print axioms refinement
#print axioms indistinguishable
#print axioms failure_sticks
#print axioms success_origin
#print axioms need_new_effect
#print axioms completion_pass
#print axioms completion_failure
end Weftlark.Evidence
