import Std

/-!
Projection of Weftlark 0.2 sections 3–5 onto one serialized resource. A step is
an accepted change, not a raw JSON event. A timeout before rejection can
therefore produce a barrier. See FORMAL.md for the abstraction boundary.
-/
namespace Weftlark.Control

inductive Phase where
  | idle | running | waiting | review | retiring | closed
  deriving DecidableEq, Repr

structure Window where
  tick : Nat
  expires : Nat
  deadline : Nat
  lower : Nat
  ttl : Nat

def Usable (w : Window) (now : Nat) : Prop :=
  0 < w.tick ∧ now + w.tick < w.expires ∧ w.expires ≤ w.deadline ∧
  now + w.tick < w.lower + w.ttl

structure Gate where
  gen : Nat       -- configured floor until the first grant
  phase : Phase
  seq : Nat       -- greatest proposal accepted in this generation
  pending : Option Window
  lastEnd : Nat   -- time watermark across generations

structure Write where
  gen : Nat
  seq : Nat
  start : Nat
  stop : Nat

/-- The actual successful synchronous commit, with the stored window. -/
def Emits (s : Gate) (a : Write) (t : Gate) : Prop :=
  ∃ w, s.pending = some w ∧ s.phase = .running ∧
    a.gen = s.gen ∧ a.seq = s.seq ∧ s.lastEnd ≤ a.start ∧
    Usable w a.start ∧ a.stop = a.start + w.tick ∧
    t = { s with pending := none, lastEnd := a.stop }

inductive Step : Gate → Gate → Prop where
  | skip {s} : Step s s
  | grant {s : Gate} {g} (ready : s.phase = .idle ∨ s.phase = .closed)
      (newer : s.gen < g) : Step s ⟨g, .running, 0, none, s.lastEnd⟩
  | propose {s : Gate} {n now w} (run : s.phase = .running)
      (newer : s.seq < n) (valid : Usable w now) :
      Step s { s with seq := n, pending := some w }
  | observe {s : Gate} : Step s { s with pending := none }
  | ask {s : Gate} (run : s.phase = .running) :
      Step s { s with phase := .waiting, pending := none }
  | advise {s : Gate} (wait : s.phase = .waiting) :
      Step s { s with phase := .review }
  | resume {s : Gate} (review : s.phase = .review) :
      Step s { s with phase := .running }
  | write {s a t} (sent : Emits s a t) : Step s t
  | retire {s : Gate} : Step s { s with phase := .retiring, pending := none }
  | exit {s : Gate} (retired : s.phase = .retiring) :
      Step s { s with phase := .closed }

/-- Arbitrarily many intermediate steps, including zero. -/
inductive Path : Gate → Gate → Prop where
  | refl (s) : Path s s
  | snoc {s t u} (p : Path s t) (e : Step t u) : Path s u

/-- A past emission is below the generation/sequence frontier.
At equality there cannot still be an unconsumed proposal. -/
def Past (a : Write) (s : Gate) : Prop :=
  a.stop ≤ s.lastEnd ∧ (a.gen < s.gen ∨
    (a.gen = s.gen ∧ (a.seq < s.seq ∨ (a.seq = s.seq ∧ s.pending = none))))

theorem past_after_write {s a t} (h : Emits s a t) : Past a t := by
  obtain ⟨_, _, _, hg, hn, _, _, _, rfl⟩ := h
  simp [Past, hg, hn]

theorem past_step {s t a} (h : Past a s) (step : Step s t) : Past a t := by
  unfold Past at *
  cases step with
  | skip => exact h
  | write sent =>
    obtain ⟨_, _, _, _, _, _, ⟨_, _, _, _⟩, _, rfl⟩ := sent
    simp only
    grind
  | _ => simp only; grind

theorem Path.invariant {P : Gate → Prop} {s t} (path : Path s t) (h : P s)
    (keep : ∀ {x y}, P x → Step x y → P y) : P t := by
  induction path with
  | refl => exact h
  | snoc _ e ih => exact keep ih e

/-- A pending candidate never crosses a waiting or review phase. -/
theorem pending_only_running {s t : Gate} (clear : s.pending = none) (path : Path s t) :
    t.pending ≠ none → t.phase = .running := by
  apply path.invariant (P := fun x => x.pending ≠ none → x.phase = .running) (by simp [clear])
  intro x y h step
  cases step with
  | skip => exact h
  | write sent =>
    obtain ⟨_, _, _, _, _, _, _, _, rfl⟩ := sent
    simp
  | _ => simp only; grind

/-- Only a fresh proposal can restore a pending window after a clear. -/
theorem proposal_origin {s t : Gate} {w}
    (clear : s.pending = none) (path : Path s t) (pending : t.pending = some w) :
    ∃ time, Usable w time := by
  induction path with
  | refl => simp [clear] at pending
  | snoc _ e ih =>
    cases e with
    | propose _ _ valid => simp only [Option.some.injEq] at pending; subst w; exact ⟨_, valid⟩
    | write sent =>
      obtain ⟨_, _, _, _, _, _, _, _, rfl⟩ := sent
      contradiction
    | _ => first | exact ih pending | contradiction

/-- Every pair of actual writes, even with arbitrary intervening events. -/
theorem ordered_writes {s t u v a b}
    (first : Emits s a t) (between : Path t u) (second : Emits u b v) :
    a.stop ≤ b.start ∧ (a.gen < b.gen ∨ (a.gen = b.gen ∧ a.seq < b.seq)) := by
  have past := between.invariant (P := Past a) (past_after_write first) past_step
  obtain ⟨_, _, _, _, _, _, _, _, _⟩ := second
  unfold Past at past
  grind

def Retired (g : Nat) (s : Gate) : Prop :=
  g < s.gen ∨ (g = s.gen ∧ (s.phase = .retiring ∨ s.phase = .closed))

theorem retired_step {g s t} (h : Retired g s) (step : Step s t) : Retired g t := by
  unfold Retired at *
  cases step with
  | skip => exact h
  | write sent =>
    obtain ⟨_, _, _, _, _, _, _, _, rfl⟩ := sent
    exact h
  | _ => simp only; grind

/-- A barrier cannot be undone by a reply, a close, or a later grant. -/
theorem no_return {s : Gate} {t u b}
    (between : Path { s with phase := .retiring, pending := none } t)
    (later : Emits t b u) : s.gen < b.gen := by
  have h := between.invariant (P := Retired s.gen) (by simp [Retired]) retired_step
  obtain ⟨_, _, _, _, _, _, _, _, _⟩ := later
  unfold Retired at h
  grind

/-- Checking the earliest possible sample covers every possible true time. -/
theorem entire_tick {s a t} (h : Emits s a t) :
    ∃ w, s.pending = some w ∧ a.start < a.stop ∧ a.stop < w.expires ∧ w.expires ≤ w.deadline ∧
      ∀ actual : Nat, w.lower ≤ actual → a.stop < actual + w.ttl := by
  obtain ⟨w, hp, _, _, _, _, ⟨_, _, _, _⟩, _, _⟩ := h
  exact ⟨w, hp, by omega, by omega, by omega, by intros; omega⟩

-- A proposal at 7 fits. Reusing that decision at 8 would touch the TTL limit.
example : Usable ⟨2, 12, 15, 0, 10⟩ 7 ∧ ¬ Usable ⟨2, 12, 15, 0, 10⟩ 8 := by
  simp [Usable]

-- The order theorem has a concrete instance with two adjacent writes.
example : ∃ s t u v, Emits s ⟨7, 1, 1, 3⟩ t ∧ Path t u ∧ Emits u ⟨7, 2, 3, 5⟩ v := by
  let w : Window := ⟨2, 12, 15, 0, 10⟩
  refine ⟨⟨7, .running, 1, some w, 0⟩, ⟨7, .running, 1, none, 3⟩,
    ⟨7, .running, 2, some w, 3⟩, ⟨7, .running, 2, none, 5⟩,
    ⟨w, by simp [w, Usable]⟩, .snoc (.refl _) (.propose (now := 3) rfl (by decide) ?_),
    ⟨w, by simp [w, Usable]⟩⟩
  simp [w, Usable]

#print axioms pending_only_running
#print axioms proposal_origin
#print axioms ordered_writes
#print axioms no_return
#print axioms entire_tick
end Weftlark.Control
