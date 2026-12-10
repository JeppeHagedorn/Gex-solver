//! find_combo: is an infinite mana loop startable right now? Exact; a pure function of the game state, cached on
//! a 128-bit hash of it (find_combo_diag: uncached, with the reason when there is none, for the viewer).
use crate::av::Av;
use crate::cards::{Card, Kind, Target, What, C};
use crate::game::{Game, Zone};

pub const MIN_LOOP_PRODUCTION: i32 = 7;

pub fn min_loop_production(g: &Game) -> i32 {
    // a gift regrowth in reach makes a break-even loop a win: one mana less is enough
    let gift = g.hand.iter().chain(g.gy.iter()).any(|&c| g.cd(c).p.gift_draw) as i32;
    if g.discount() > 0 { 5 - gift } else { MIN_LOOP_PRODUCTION - gift }
}

#[derive(Clone, Debug, Default)]
pub struct ComboRes {
    pub czc: Option<String>,
    pub untappers: Vec<String>,
    pub shigeki_regrowth: String,
    pub extra_regrowths: Vec<String>,
    pub keeper: Option<String>,
    pub equipment: Option<String>,
    pub net_per_loop: i32,
    /// the loop's mana, one entry per part (text, mana it adds or costs per iteration); the entries sum to net_per_loop
    pub loop_steps: Vec<(String, i32)>,
    /// how the line is played from this position, step by step as the solver checked it: (text, green, other mana
    /// after the step). Only for games with `explain` on (the traced game); empty otherwise.
    pub story: Vec<(String, i32, i32)>,
    pub line: String,
    pub tutored: Option<String>,
    pub setup: Option<String>,
    pub turn: i32,
}

#[inline]
pub fn is_untap_kind(k: Kind) -> bool {
    k == Kind::Untapper || k == Kind::Druid
}

pub fn regrowth_ok(r: &Card, c: &Card) -> bool {
    match r.p.target {
        Target::Any => true,
        Target::Green => c.is_green,
        Target::Permanent => c.is_permanent,
        Target::Creature => c.is_creature,
        Target::CreatureLand => c.is_creature || c.is_land,
        Target::Cdc => c.is_creature || c.types & (crate::cards::T_ARTIFACT | crate::cards::T_ENCHANTMENT) != 0 || c.is_land,
        Target::Season => c.is_creature || c.types & crate::cards::T_ENCHANTMENT != 0,
        Target::Enchantment => c.types & crate::cards::T_ENCHANTMENT != 0,
        Target::None => false,
    }
}

#[derive(Clone, Copy)]
pub struct Counts {
    basics: i32,
    forests: i32,
    all: i32,
    nbf: i32,
    nf: i32,
}

pub fn land_counts(g: &Game) -> Counts {
    let (mut basics, mut forests, mut all, mut nbf, mut nf) = (0, 0, 0, 0, 0);
    for land in &g.lands {
        let c = g.cd(land.card.unwrap());
        let y = if c.p.mana > 0 { c.p.mana } else { 1 } + land.bonus + g.heartbeats();
        all += y;
        if c.is_basic {
            basics += y;
        }
        if c.is_forest {
            forests += y;
            nf += 1;
            if c.is_basic {
                nbf += 1;
            }
        }
    }
    Counts { basics, forests, all, nbf, nf }
}

#[derive(Clone, Copy)]
pub struct Prod {
    pub basics: i32,
    pub forests: i32,
    pub all: i32,
}

impl Prod {
    #[inline]
    pub fn get(&self, w: What) -> i32 {
        match w {
            What::Basics => self.basics,
            What::Forests => self.forests,
            What::All => self.all,
        }
    }
}

pub fn productions_c(keepers: i32, c: &Counts) -> Prod {
    Prod { basics: c.basics + keepers * c.nbf, forests: c.forests + keepers * c.nf, all: c.all + keepers * c.nf }
}

pub fn productions(g: &Game, keepers: i32) -> Prod {
    productions_c(keepers, &land_counts(g))
}

/// The per-iteration mana of a found loop, part by part, with the same arithmetic as the candidate search
/// (find_combo): Channel's {G}{G}, {2} per card the Channel returns, each untap's production minus the untapper's
/// cost (and the equip for Llanowar Druid), and each regrowth's cost. Only for the result shown to people.
fn loop_breakdown(g: &Game, k0: i32, counts: &Counts, cand: &Cand) -> Vec<(String, i32)> {
    let cd = |c: C| g.cd(c);
    let cost = |c: C| g.spell_cost(cd(c));
    let st = &cand.setup;
    let keepers = k0 + if st.ksrc.is_some() { 1 } else { 0 };
    let prod = productions_c(keepers, counts);
    let what = |u: C| -> (i32, &'static str) {
        let uc = cd(u);
        if uc.kind == Kind::Druid {
            (prod.forests, "Forests")
        } else {
            match uc.p.what {
                What::Basics => (prod.basics, "basic lands"),
                What::Forests => (prod.forests, "Forests"),
                What::All => (prod.all, "lands"),
            }
        }
    };
    let keep = if keepers > 0 { format!(" (Keeper x{keepers})") } else { String::new() };
    let untap = |u: C| -> (String, i32) {
        let (p, w) = what(u);
        let eq = if cd(u).kind == Kind::Druid { st.eq_cost.unwrap_or(0) } else { 0 };
        let eqs = if eq > 0 { format!(", equip {eq}") } else { String::new() };
        (format!("untap {w} +{p}{keep}, cast {} -{}{eqs}", cd(u).name, cost(u)), p - cost(u) - eq)
    };
    // Channel is {X}{X}{G}{G}, X = the cards it returns: {G}{G} here, each returned card's {2} on its own line
    let x = cand.s.len() + 1 + cand.extras.len();
    let mut out: Vec<(String, i32)> = vec![(
        format!("Channel Shigeki, X={x}: {{{}}}{{G}}{{G}} in all ({{G}}{{G}} here, {{2}} per card it returns below)", 2 * x),
        -2,
    )];
    for &u in cand.s.iter() {
        let (t, v) = untap(u);
        out.push((format!("{}: Channel returns it {{2}}, {t}", cd(u).name), v - 2));
    }
    out.push((format!("{} returns Shigeki to hand: Channel returns it {{2}}, cast -{}", cd(cand.r0).name, cost(cand.r0)),
              -cost(cand.r0) - 2));
    if let Some(u) = cand.r0_druid {
        let (t, v) = untap(u);
        out.push((format!("{} 2nd slot re-buys {}: {t}", cd(cand.r0).name, cd(u).name), v));
    }
    for &(r, u) in cand.extras.iter() {
        let (t, v) = untap(u);
        out.push((format!("{} re-buys {}: Channel returns it {{2}}, cast -{}, {t}", cd(r).name, cd(u).name, cost(r)),
                  v - cost(r) - 2));
    }
    debug_assert_eq!(out.iter().map(|x| x.1).sum::<i32>(), cand.net);
    out
}

#[derive(Clone, Copy, PartialEq, Eq, Default)]
enum Src {
    #[default]
    Hand,
    Gy,
    Bf,
}

#[derive(Clone, Copy)]
struct Setup {
    ksrc: Option<Src>,
    kcard: Option<C>,
    eq_cost: Option<i32>,
    eq_src: Option<Src>,
    eq_card: Option<C>,
}

type S8 = Av<C, 16>; // untappers / loop sets
type R24 = Av<C, 32>; // regrowths
type Ex = Av<(C, C), 32>; // extra regrowths: (regrowth, untapper it re-buys)

struct Cand {
    net: i32,
    setup: Setup,
    s: S8,
    r0: C,
    r0_druid: Option<C>,
    extras: Ex,
}

/// itertools.combinations(range(n), k) in Python's order.
pub fn combos(n: usize, k: usize, mut f: impl FnMut(&[usize]) -> bool) {
    if k > n {
        return;
    }
    assert!(k <= 32);
    let mut buf = [0usize; 32];
    for (i, b) in buf.iter_mut().enumerate().take(k) {
        *b = i;
    }
    let idx = &mut buf[..k];
    loop {
        if f(idx) {
            return;
        }
        // rightmost position that can still advance
        let mut i = k;
        loop {
            if i == 0 {
                return;
            }
            i -= 1;
            if idx[i] != i + n - k {
                break;
            }
        }
        idx[i] += 1;
        for j in i + 1..k {
            idx[j] = idx[j - 1] + 1;
        }
    }
}

/// Receives the values of a state key (a Vec for debugging, or the 128-bit hash the caches use).
pub trait KeySink {
    fn push(&mut self, v: i32);
}

impl KeySink for Vec<i32> {
    fn push(&mut self, v: i32) {
        Vec::push(self, v);
    }
}

/// Ends a list in a key (all list items are >= 0).
pub const SEP: i32 = -1;

/// Two independent 64-bit hashes of the pushed sequence: the caches' key. Two different states collide with
/// probability ~2^-128 per pair, so cached results are those of the exact state.
#[derive(Clone, Copy)]
pub struct H128 {
    a: u64,
    b: u64,
}

impl H128 {
    pub fn new() -> H128 {
        H128 { a: 0x243F_6A88_85A3_08D3, b: 0x1319_8A2E_0370_7344 }
    }
    pub fn finish(&self) -> u128 {
        ((self.a as u128) << 64) | self.b as u128
    }
}

#[inline]
fn mix64(mut z: u64) -> u64 {
    z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
    z ^ (z >> 31)
}

impl KeySink for H128 {
    #[inline]
    fn push(&mut self, v: i32) {
        let x = v as u32 as u64;
        self.a = mix64(self.a ^ x.wrapping_add(0x9E37_79B9_7F4A_7C15));
        self.b = mix64(self.b.rotate_left(23).wrapping_add(x.wrapping_mul(0xD6E8_FEB8_6659_FD93)) ^ 0x632B_E59B_D9B4_E019);
    }
}

/// Everything find_combo reads (Python: solver._state_key) except the floating mana, which state_hash adds
/// last. Lists end with SEP.
pub fn state_key_body(g: &Game, k: &mut impl KeySink) {
    let rel = |kind: Kind| matches!(kind, Kind::Untapper | Kind::Druid | Kind::Regrowth | Kind::HasteEquip | Kind::Keeper);
    for zone in [&g.hand, &g.gy] {
        for &c in zone.iter() {
            if rel(g.cd(c).kind) {
                k.push(c as i32);
            }
        }
        k.push(SEP);
    }
    for p in &g.creatures {
        if let Some(c) = p.card {
            if matches!(g.cd(c).kind, Kind::Druid | Kind::Keeper | Kind::ShangChi) {
                k.push(c as i32 * 4 + 2 * p.sick as i32 + p.tapped as i32);
            }
        }
    }
    k.push(SEP);
    for a in &g.artifacts {
        let c = g.cd(a.card.unwrap());
        if c.kind == Kind::HasteEquip {
            k.push(c.p.equip);
        }
    }
    k.push(SEP);
    let lc = land_counts(g);
    for v in [
        lc.basics,
        lc.forests,
        lc.all,
        lc.nbf,
        lc.nf,
        g.sz as i32,
        g.s_sick as i32,
        g.s_hasted as i32,
        g.tax,
        g.whatif_pool_g.unwrap_or(i32::MIN),
        g.whatif_pre_keeper,
        g.discount(),
        g.creature_haste() as i32,
        g.pool_a,
        g.pact_due,
        g.lost as i32,
    ] {
        k.push(v);
    }
    // the ledger decides Keeper's credit for Forests tapped after it
    let d = g.ledger.digest();
    k.push(d as i32);
    k.push((d >> 32) as i32);
}

thread_local! {
    // results boxed: a compact table (most entries are None) keeps lookups in the CPU cache
    static CACHE: std::cell::RefCell<rustc_hash::FxHashMap<u128, Option<Box<ComboRes>>>> = Default::default();
}
const CACHE_MAX: usize = 1_000_000;

/// Empty the solver cache (each request starts fresh: in the WebAssembly build one instance serves many requests,
/// possibly for different decks, whose card ids would collide in the cache).
pub fn clear_cache() {
    CACHE.with(|c| c.borrow_mut().clear());
}

/// The cache key of the solver state.
pub fn state_hash(g: &Game) -> H128 {
    crate::prof!(10);
    let mut h = H128::new();
    state_key_body(g, &mut h);
    h.push(g.pool_g);
    h.push(g.pool_c + g.spawns);
    h
}

/// find_combo, cached on the solver state (like Python's _CACHE): a pure function of the state key.
pub fn find_combo(g: &Game) -> Option<ComboRes> {
    find_combo_keyed(g, state_hash(g).finish())
}

/// find_combo with the state key already computed (`state_hash(g).finish()`).
pub fn find_combo_keyed(g: &Game, key: u128) -> Option<ComboRes> {
    crate::prof!(16);
    if let Some(r) = CACHE.with(|c| c.borrow().get(&key).map(|r| r.as_deref().cloned())) {
        // a hit from an unexplained game has no story: solve again for the explained one
        if !(g.explain && r.as_ref().map_or(false, |r| r.story.is_empty())) {
            return r;
        }
    }
    let r = find_combo_raw(g, None);
    CACHE.with(|c| {
        let mut c = c.borrow_mut();
        if c.len() >= CACHE_MAX {
            c.clear();
        }
        c.insert(key, r.clone().map(Box::new));
    });
    r
}

/// Why find_combo found nothing (for the viewer): the blocker, and the closest loop it considered.
#[derive(Default, Debug, Clone)]
pub struct Diag {
    pub blocker: Option<String>,
    pub best_net: Option<i32>,
    pub best_loop: Option<String>,
}

/// find_combo with diagnostics (uncached; for the viewer's snapshots).
pub fn find_combo_diag(g: &Game) -> (Option<ComboRes>, Diag) {
    let mut d = Diag::default();
    let r = find_combo_raw(g, Some(&mut d));
    (r, d)
}

fn find_combo_raw(g: &Game, mut diag: Option<&mut Diag>) -> Option<ComboRes> {
    crate::prof!(0);
    if g.lost {
        return None;
    }
    let db = g.db;
    let cd = |c: C| -> &'static Card { &db.cards[c as usize] };
    let cost = |c: C| g.spell_cost(cd(c));
    let hand = &g.hand;
    let gy = &g.gy;
    let druid_bf: Option<usize> = g
        .creatures
        .iter()
        .position(|p| !p.tapped && p.card.map_or(false, |c| cd(c).kind == Kind::Druid));
    let mut unt = S8::new();
    for &c in hand.iter().chain(gy.iter()) {
        if is_untap_kind(cd(c).kind) {
            unt.push(c);
        }
    }
    if let Some(i) = druid_bf {
        unt.push(g.creatures[i].card.unwrap());
    }
    let mut block = |diag: &mut Option<&mut Diag>, why: &str| {
        if let Some(d) = diag.as_deref_mut() {
            d.blocker = Some(why.to_string());
        }
    };
    if unt.is_empty() {
        block(&mut diag, "no untapper (Early Harvest / Rude Awakening / Llanowar Druid) in hand or graveyard");
        return None;
    }
    let mut regs = R24::new();
    for &c in hand.iter().chain(gy.iter()) {
        if cd(c).kind == Kind::Regrowth {
            regs.push(c);
        }
    }
    if regs.is_empty() {
        block(&mut diag, "no Regrowth effect in hand or graveyard");
        return None;
    }
    if g.sz == Zone::Gy && !hand.iter().any(|&c| cd(c).kind == Kind::Regrowth && g.gift_ok(c)) {
        block(&mut diag, "Shigeki is in the graveyard and no Regrowth in hand");
        return None;
    }

    let eq_bf: Option<i32> = g
        .artifacts
        .iter()
        .filter(|a| cd(a.card.unwrap()).kind == Kind::HasteEquip)
        .map(|a| cd(a.card.unwrap()).p.equip)
        .min();
    let first_eq = |zone: &Vec<C>| -> Option<C> {
        // sorted by cost + equip (stable), first element = first minimal
        let mut best: Option<C> = None;
        for &c in zone {
            if cd(c).kind != Kind::HasteEquip {
                continue;
            }
            let v = cd(c).cost() + cd(c).p.equip;
            if best.map_or(true, |b| v < cd(b).cost() + cd(b).p.equip) {
                best = Some(c);
            }
        }
        best
    };
    let eq_hand = first_eq(hand);
    let eq_gy = first_eq(gy);
    let keeper_hand = hand.iter().copied().find(|&c| cd(c).kind == Kind::Keeper);
    let keeper_gy = gy.iter().copied().find(|&c| cd(c).kind == Kind::Keeper);
    let k0 = g.keepers();
    let counts = land_counts(g);

    let prod_max = productions_c(k0 + if keeper_hand.is_some() || keeper_gy.is_some() { 1 } else { 0 }, &counts).all;
    if prod_max < min_loop_production(g) && diag.is_none() {
        return None;
    }
    crate::prof!(8);
    // r0 choices: first regrowth of each signature (gen, green, target, slots, in_hand)
    let mut r0_choices = R24::new();
    let mut seen_sig: Vec<(i32, i32, Target, i32, bool)> = Vec::new();
    for &r in regs.iter() {
        let rc = cd(r);
        let sig = (rc.gen, rc.green, rc.p.target, rc.p.slots, hand.contains(&r));
        if !seen_sig.contains(&sig) {
            seen_sig.push(sig);
            r0_choices.push(r);
        }
    }

    let mut keeper_opts: Av<(Option<Src>, Option<C>), 3> = Av::new();
    keeper_opts.push((None, None));
    if let Some(k) = keeper_hand {
        keeper_opts.push((Some(Src::Hand), Some(k)));
    }
    if let Some(k) = keeper_gy {
        keeper_opts.push((Some(Src::Gy), Some(k)));
    }
    let mut eq_opts: Av<(Option<i32>, Option<Src>, Option<C>), 3> = Av::new();
    if let Some(e) = eq_bf {
        eq_opts.push((Some(e), Some(Src::Bf), None));
    } else {
        eq_opts.push((None, None, None));
        if let Some(e) = eq_hand {
            eq_opts.push((Some(cd(e).p.equip), Some(Src::Hand), Some(e)));
        }
        if let Some(e) = eq_gy {
            eq_opts.push((Some(cd(e).p.equip), Some(Src::Gy), Some(e)));
        }
    }

    let mut candidates: Vec<Cand> = Vec::new();
    for &(ksrc, kcard) in keeper_opts.iter() {
        let prod = productions_c(k0 + if ksrc.is_some() { 1 } else { 0 }, &counts);
        for &(eq_cost, eq_src, eq_card) in eq_opts.iter() {
            // gains, in unt order (dict insertion order)
            let mut gains: Av<(C, i32), 16> = Av::new();
            for &u in unt.iter() {
                let uc = cd(u);
                if uc.kind == Kind::Druid {
                    match eq_cost {
                        None if g.creature_haste() => gains.push((u, prod.forests - cost(u))),
                        None => continue,
                        Some(e) => gains.push((u, prod.forests - cost(u) - e)),
                    }
                } else {
                    gains.push((u, prod.get(uc.p.what) - cost(u)));
                }
            }
            let gain = |u: C| -> i32 { gains.iter().find(|t| t.0 == u).unwrap().1 };
            let mut loopable = S8::new();
            for t in gains.iter() {
                if t.1 > 0 {
                    loopable.push(t.0);
                }
            }
            let setup = Setup { ksrc, kcard, eq_cost, eq_src, eq_card };
            // Every simulation of this setup starts with the same payments (Keeper / equipment from hand,
            // Shigeki back to hand): if those fail, all its candidates fail. Skipping them is exact.
            // (with diagnostics, keep them: the closest loop and the candidate count include them)
            if diag.is_none() && !prefix_ok(g, &setup, druid_bf, productions_c(k0 + (ksrc == Some(Src::Hand)) as i32, &counts).forests) {
                continue;
            }
            for n in 1..=loopable.len() {
                combos(loopable.len(), n, |idx| {
                    let mut s = S8::new();
                    for &i in idx.iter() {
                        s.push(loopable[i]);
                    }
                    let base: i32 = s.iter().map(|&u| gain(u) - 2).sum::<i32>() - 2;
                    // best extra per regrowth
                    let mut extra_of: Av<(C, C, i32), 32> = Av::new(); // (r, best_u, best_v)
                    for &r in regs.iter() {
                        let mut best_u: Option<C> = None;
                        let mut best_v = 0;
                        for &u in s.iter() {
                            if regrowth_ok(cd(r), cd(u)) {
                                let v = gain(u) - cost(r) - 2;
                                if v > best_v {
                                    best_u = Some(u);
                                    best_v = v;
                                }
                            }
                        }
                        if let Some(bu) = best_u {
                            extra_of.push((r, bu, best_v));
                        }
                    }
                    for &r0 in r0_choices.iter() {
                        if !regrowth_ok(cd(r0), g.cd(g.cmd)) {
                            continue;
                        }
                        let mut net = base - cost(r0) - 2;
                        let mut r0_druid = None;
                        if cd(r0).p.slots >= 2 {
                            for &u in s.iter() {
                                if cd(u).kind == Kind::Druid && regrowth_ok(cd(r0), cd(u)) {
                                    r0_druid = Some(u);
                                    net += gain(u);
                                }
                            }
                        }
                        // ext: regs order, filtered, stable-sorted by -v
                        let mut ext: Av<(C, C, i32), 32> = Av::new();
                        for &r in regs.iter() {
                            if r == r0 {
                                continue;
                            }
                            if let Some(e) = extra_of.iter().find(|e| e.0 == r) {
                                ext.push(*e);
                            }
                        }
                        ext.as_mut_slice().sort_by_key(|e| -e.2);
                        if let Some(d) = diag.as_deref_mut() {
                            let full = net + ext.iter().map(|e| e.2).sum::<i32>();
                            if full > d.best_net.unwrap_or(-999) {
                                d.best_net = Some(full);
                                let us: Vec<&str> = s.iter().map(|&u| cd(u).name.as_str()).collect();
                                let mut l = format!("{} / {}", us.join("+"), cd(r0).name);
                                for e in ext.iter() {
                                    l += &format!(" / {}", cd(e.0).name);
                                }
                                d.best_loop = Some(l);
                            }
                        }
                        for k in (0..=ext.len()).rev() {
                            let nk = net + ext.as_slice()[..k].iter().map(|e| e.2).sum::<i32>();
                            // break-even is enough when a gift regrowth is cast every round (draw-out)
                            let gift = cd(r0).p.gift_draw || ext.as_slice()[..k].iter().any(|e| cd(e.0).p.gift_draw);
                            if nk > 0 || (nk == 0 && gift) {
                                let mut extras = Ex::new();
                                for e in &ext.as_slice()[..k] {
                                    extras.push((e.0, e.1));
                                }
                                candidates.push(Cand { net: nk, setup, s, r0, r0_druid, extras });
                            }
                        }
                    }
                    false
                });
            }
        }
    }
    if candidates.is_empty() {
        if let Some(d) = diag.as_deref_mut() {
            d.blocker = Some(match d.best_net {
                None => "no untapper makes more mana than it costs yet (too few lands / no haste for Druid)".to_string(),
                Some(b) => format!("best loop loses {} mana per iteration: need that much more per untap", 1 - b),
            });
        }
        return None;
    }
    // Python's stable sort by (-net, size): sort small (key, index) pairs instead of moving the candidates.
    let mut order: Vec<(i32, i32, u32)> = candidates
        .iter()
        .enumerate()
        .map(|(i, t)| (-t.net, (t.s.len() + t.extras.len()) as i32 + if t.setup.ksrc.is_some() { 1 } else { 0 }, i as u32))
        .collect();
    order.sort_unstable(); // the index makes every key distinct, so this equals a stable sort
    for &(_, _, ci) in &order {
        let cand = &candidates[ci as usize];
        let (cs, cx, ua) = (cand.s.as_slice(), cand.extras.as_slice(), unt.as_slice());
        let mut czc: Option<(S8, bool)> = None;
        let mut ok = simulate(g, k0, &cand.setup, cs, cand.r0, cand.r0_druid, cx, druid_bf, ua, &counts, None);
        if !ok && cand.setup.eq_cost.is_some() {
            // Command Zone Channeling openers, in Python's _czc_options order
            let dcard = druid_bf.map(|i| g.creatures[i].card.unwrap());
            let mut in_gy = S8::new();
            for &u in cs {
                if !g.hand.contains(&u) && Some(u) != dcard {
                    in_gy.push(u);
                }
            }
            let kopts: &[bool] = if cand.setup.ksrc == Some(Src::Gy) { &[false, true] } else { &[false] };
            for n in 1..=in_gy.len() {
                combos(in_gy.len(), n, |idx| {
                    let mut a = S8::new();
                    for &i in idx.iter() {
                        a.push(in_gy[i]);
                    }
                    for &ck in kopts {
                        if simulate(g, k0, &cand.setup, cs, cand.r0, cand.r0_druid, cx, druid_bf, ua, &counts, Some((a.as_slice(), ck))) {
                            czc = Some((a, ck));
                            return true;
                        }
                    }
                    false
                });
                if czc.is_some() {
                    ok = true;
                    break;
                }
            }
        }
        if ok {
            let mut pieces: Vec<String> = cand.s.iter().map(|&u| cd(u).name.clone()).collect();
            pieces.sort();
            pieces.dedup();
            let st = &cand.setup;
            let czc_desc = czc.map(|(a, czk)| {
                let mut got: Vec<String> = a.iter().map(|&u| cd(u).name.clone()).collect();
                if czk {
                    got.push(cd(st.kcard.unwrap()).name.clone());
                }
                if st.eq_src == Some(Src::Gy) {
                    got.push(cd(st.eq_card.unwrap()).name.clone());
                }
                format!("Channel X={} for {}, Shigeki to the command zone", got.len(), got.join(", "))
            });
            let mut extra: Vec<String> = cand.extras.iter().map(|&(r, _)| cd(r).name.clone()).collect();
            if cand.r0_druid.is_some() {
                extra.push(format!("{} (2nd slot)", cd(cand.r0).name));
            }
            let src_name = |s: Src| match s {
                Src::Hand => "hand",
                Src::Gy => "gy",
                Src::Bf => "bf",
            };
            let frank = !cand.extras.is_empty() || cand.r0_druid.is_some() || cand.s.len() > 1;
            let draw_out = cand.net == 0;
            let loop_steps = loop_breakdown(g, k0, &counts, cand);
            let mut story = Vec::new();
            if g.explain {
                let cz = czc.as_ref().map(|(a, ck)| (a.as_slice(), *ck));
                let _ = simulate_inner(g, k0, &cand.setup, cs, cand.r0, cand.r0_druid, cx, druid_bf, ua, &counts, cz, Some(&mut story));
            }
            return Some(ComboRes {
                czc: czc_desc,
                untappers: pieces.clone(),
                shigeki_regrowth: cd(cand.r0).name.clone(),
                extra_regrowths: extra,
                keeper: match st.ksrc {
                    Some(s) => Some(format!("from {}", src_name(s))),
                    None => {
                        if k0 != 0 {
                            Some("on battlefield".to_string())
                        } else {
                            None
                        }
                    }
                },
                equipment: st.eq_card.map(|e| format!("{} from {}", cd(e).name, src_name(st.eq_src.unwrap()))),
                net_per_loop: cand.net,
                loop_steps,
                story,
                line: pieces.join("+") + if frank { " (frankenstein)" } else { "" } + if draw_out { " (draw-out)" } else { "" },
                tutored: None,
                setup: None,
                turn: 0,
            });
        }
    }
    if let Some(d) = diag.as_deref_mut() {
        d.blocker = Some(format!(
            "{} mana-positive loop(s) exist but none can be started this turn (not enough floating mana / Shigeki not reachable)",
            candidates.len()
        ));
    }
    None
}

struct Fail;

fn pay_pool(pool: &mut [i32; 3], gen: i32, green: i32, ability: bool) -> bool {
    let available = if ability { pool[2] } else { 0 };
    if pool[0] + available < green || pool[0] + pool[1] + available < gen + green {
        return false;
    }
    let ability_green = available.min(green);
    let ability_generic = (available - ability_green).min(gen);
    if ability {
        pool[2] -= ability_green + ability_generic;
    }
    pool[0] -= green - ability_green;
    let generic = gen - ability_generic;
    let colorless = pool[1].min(generic);
    pool[1] -= colorless;
    pool[0] -= generic - colorless;
    true
}

/// The setup-only start of simulate_inner (up to "Shigeki in hand"): false iff it fails there.
fn prefix_ok(g: &Game, setup: &Setup, druid_bf: Option<usize>, forests: i32) -> bool {
    let db = g.db;
    let cd = |c: C| -> &'static Card { &db.cards[c as usize] };
    let Setup { ksrc, kcard, eq_cost, eq_src, eq_card } = *setup;
    let mut pool = [g.pool_g, g.pool_c + g.spawns, g.pool_a];
    let st_eq = matches!(eq_src, Some(Src::Bf) | Some(Src::Hand));
    let eqc = eq_cost.unwrap_or(0);
    let pay = |pool: &mut [i32; 3], gen: i32, green: i32| pay_pool(pool, gen, green, false);
    if ksrc == Some(Src::Hand) {
        let kc = cd(kcard.unwrap());
        if !pay(&mut pool, g.spell_gen(kc), kc.green) {
            return false;
        }
        let base = g.whatif_pool_g.unwrap_or(g.pool_g);
        let left = base - g.whatif_pre_keeper - g.spell_cost(kc);
        pool[0] += g.ledger.keeper_credit(left, left);
    }
    let druid_sick = druid_bf.map(|di| g.creatures[di].sick && !g.creature_haste());
    if druid_sick == Some(false) {
        pool[0] += forests;
    }
    if eq_src == Some(Src::Hand) && !pay(&mut pool, cd(eq_card.unwrap()).gen, 0) {
        return false;
    }
    if druid_sick == Some(true) && st_eq {
        if !pay(&mut pool, eqc, 0) {
            return false;
        }
        pool[0] += forests;
    }
    match g.sz {
        Zone::Bf => {
            if g.s_sick && !g.s_hasted && !g.creature_haste() && (!st_eq || !pay(&mut pool, eqc, 0)) {
                return false;
            }
            pay_pool(&mut pool, 1, 1, true)
        }
        Zone::Cz => st_eq && pay(&mut pool, (1 + 2 * g.tax - g.discount()).max(0), 1) && pay(&mut pool, eqc, 0) && pay_pool(&mut pool, 1, 1, true),
        Zone::Gy => {
            let mut r: Option<C> = None;
            for &c in &g.hand {
                if cd(c).kind == Kind::Regrowth && g.gift_ok(c) && r.map_or(true, |b| cd(c).cost() < cd(b).cost()) {
                    r = Some(c);
                }
            }
            let r = r.unwrap();
            pay(&mut pool, g.spell_gen(cd(r)), cd(r).green)
        }
        Zone::Hand => true,
    }
}

#[allow(clippy::too_many_arguments)]
fn simulate(
    g: &Game,
    k0: i32,
    setup: &Setup,
    s: &[C],
    r0: C,
    r0_druid: Option<C>,
    extras: &[(C, C)],
    druid_bf: Option<usize>,
    unt_all: &[C],
    counts: &Counts,
    czc: Option<(&[C], bool)>,
) -> bool {
    crate::prof!(9);
    match simulate_inner(g, k0, setup, s, r0, r0_druid, extras, druid_bf, unt_all, counts, czc, None) {
        Ok(b) => b,
        Err(Fail) => false,
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Default)]
enum Z {
    #[default]
    Hand,
    Bf,
    Gy,
}

#[allow(clippy::too_many_arguments)]
fn simulate_inner(
    g: &Game,
    k0: i32,
    setup: &Setup,
    s: &[C],
    r0: C,
    r0_druid: Option<C>,
    extras: &[(C, C)],
    druid_bf: Option<usize>,
    unt_all: &[C],
    counts: &Counts,
    czc: Option<(&[C], bool)>,
    mut narr: Option<&mut Vec<(String, i32, i32)>>,
) -> Result<bool, Fail> {
    let db = g.db;
    let cd = |c: C| -> &'static Card { &db.cards[c as usize] };
    let Setup { ksrc, kcard, eq_cost, eq_src, eq_card } = *setup;
    #[allow(unused_assignments, unused_mut, unused_variables)]
    let mut stage = 0usize;
    let mut pool = [g.pool_g, g.pool_c + g.spawns, g.pool_a];
    let prods = [productions_c(k0, counts), productions_c(k0 + 1, counts)];
    let mut st_k = k0;
    let mut st_eq = matches!(eq_src, Some(Src::Bf) | Some(Src::Hand));
    let eqc = eq_cost.unwrap_or(0);

    // narration (explain mode only): text, then the pool after the step
    let mut mute = false; // round 2 repeats round 1: only its total is told
    macro_rules! say {
        ($($arg:tt)*) => {
            if let (false, Some(n)) = (mute, narr.as_deref_mut()) {
                n.push((format!($($arg)*), pool[0], pool[1] + pool[2]));
            }
        };
    }
    let nm = |c: C| -> &'static str { cd(c).name.as_str() };
    let haste_src: Option<&'static str> = if narr.is_some() {
        g.creatures.iter().chain(&g.artifacts).chain(&g.enchantments).filter_map(|p| p.card)
            .find(|&c| matches!(cd(c).kind, Kind::ShangChi | Kind::Elixir)).map(nm)
    } else {
        None
    };
    // the haste equipment's name, also when it is already on the battlefield (the setup keeps only its cost then)
    let eq_name: &'static str = if narr.is_some() {
        eq_card.map(nm).or_else(|| g.artifacts.iter().filter_map(|p| p.card)
            .filter(|&c| cd(c).kind == Kind::HasteEquip).min_by_key(|&c| cd(c).p.equip).map(nm))
            .unwrap_or("the equipment")
    } else {
        ""
    };
    say!("Start: {} green + {} colorless{}, Shigeki in {}", pool[0], pool[1],
         if pool[2] > 0 { format!(" + {} for creature abilities only (Shang-Chi's mana; Channel is one)", pool[2]) } else { String::new() },
         match g.sz { Zone::Bf => "play", Zone::Cz => "the command zone", Zone::Gy => "the graveyard", Zone::Hand => "hand" });
    macro_rules! can {
        ($gen:expr, $green:expr) => {{
            let (gen, green) = ($gen, $green);
            pool[0] >= green && pool[0] - green + pool[1] >= gen
        }};
    }
    macro_rules! pay {
        ($gen:expr, $green:expr) => {{
            let (gen, green) = ($gen, $green);
            if !can!(gen, green) {
                #[cfg(feature = "prof")]
                crate::prof::imp::count(12 + stage);
                return Err(Fail);
            }
            if !pay_pool(&mut pool, gen, green, false) {
                return Err(Fail);
            }
        }};
    }
    macro_rules! ability {
        ($gen:expr, $green:expr) => {
            if !pay_pool(&mut pool, $gen, $green, true) {
                return Err(Fail);
            }
        };
    }
    let ucost = |u: C| -> (i32, i32) { (g.spell_gen(cd(u)) + if cd(u).kind == Kind::Druid { eqc } else { 0 }, cd(u).green) };
    macro_rules! prod_of {
        ($u:expr) => {
            prods[(st_k - k0) as usize].get(cd($u).p.what)
        };
    }
    macro_rules! cast_untapper {
        ($u:expr) => {{
            let u = $u;
            if cd(u).kind == Kind::Druid && !st_eq && !g.creature_haste() {
                #[cfg(feature = "prof")]
                crate::prof::imp::count(12 + stage);
                return Err(Fail);
            }
            let (gc, gr) = ucost(u);
            pay!(gc, gr);
            let n = prod_of!(u);
            pool[0] += n;
            if narr.is_some() {
                let w = if cd(u).kind == Kind::Druid { "Forests" } else {
                    match cd(u).p.what { What::Basics => "basic lands", What::Forests => "Forests", What::All => "lands" } };
                let dbl = if st_k > 0 { format!(", Keeper x{st_k} doubles them") } else { String::new() };
                if cd(u).kind == Kind::Druid {
                    let haste = if st_eq { format!("equip {eq_name} for haste") }
                        else { format!("haste from {}", haste_src.unwrap_or("your haste source")) };
                    let c = if eqc > 0 { format!("{} + equip {eqc}", gc + gr - eqc) } else { format!("{}", gc + gr) };
                    say!("Cast {} ({c}), {haste}; sacrifice it: untap your {w}, +{n}{dbl}", nm(u));
                } else {
                    say!("Cast {} ({}): untap your {w}, +{n}{dbl}", nm(u), gc + gr);
                }
            }
        }};
    }

    // (Python's `hand` set only ever loses the Regrowth paid for Shigeki, and after that it is only asked
    // about untappers, so g.hand answers the same.)
    let hand = &g.hand;
    let dcard = druid_bf.map(|i| g.creatures[i].card.unwrap());
    // pieces + their zones
    let mut pieces: Av<C, 64> = Av::new();
    for &c in s {
        pieces.push(c);
    }
    pieces.push(r0);
    for e in extras {
        pieces.push(e.0);
    }
    let mut zone: Av<Z, 64> = Av::new();
    for &c in pieces.iter() {
        zone.push(if hand.contains(&c) {
            Z::Hand
        } else if Some(c) == dcard {
            Z::Bf
        } else {
            Z::Gy
        });
    }
    let zi = |pieces: &Av<C, 64>, c: C| -> Option<usize> { pieces.iter().position(|&x| x == c) };

    if ksrc == Some(Src::Hand) {
        let kc = cd(kcard.unwrap());
        pay!(g.spell_gen(kc), kc.green);
        st_k += 1;
        let base = g.whatif_pool_g.unwrap_or(g.pool_g);
        let left = base - g.whatif_pre_keeper - g.spell_cost(kc);
        let credit = g.ledger.keeper_credit(left, left);
        pool[0] += credit;
        say!("Cast {} ({}) before tapping the Forests it doubles: +{credit}", kc.name, g.spell_cost(kc));
    }
    // Llanowar Druid on the battlefield untaps the Forests as early as it can (after Keeper doubles them):
    // before the equipment from hand, unless it is summoning sick and needs that equipment
    let druid_sick = druid_bf.map(|di| g.creatures[di].sick && !g.creature_haste());
    if druid_sick == Some(false) {
        pool[0] += prods[(st_k - k0) as usize].forests;
        if let Some(i) = zi(&pieces, dcard.unwrap()) {
            zone[i] = Z::Gy;
        }
        say!("Sacrifice the Llanowar Druid already in play: untap your Forests, +{}", prods[(st_k - k0) as usize].forests);
    }
    if eq_src == Some(Src::Hand) {
        pay!(cd(eq_card.unwrap()).gen, 0);
        say!("Cast {} ({})", nm(eq_card.unwrap()), cd(eq_card.unwrap()).gen);
    }
    if druid_sick == Some(true) && st_eq {
        pay!(eqc, 0);
        pool[0] += prods[(st_k - k0) as usize].forests;
        if let Some(i) = zi(&pieces, dcard.unwrap()) {
            zone[i] = Z::Gy;
        }
        say!("Equip {} to the Llanowar Druid in play ({eqc}) for haste; sacrifice it: untap your Forests, +{}",
             eq_name, prods[(st_k - k0) as usize].forests);
    }
    // get Shigeki into hand
    let sz = g.sz;
    match sz {
        Zone::Bf => {
            if g.s_sick && !g.s_hasted && !g.creature_haste() {
                if !st_eq {
                    return Ok(false);
                }
                pay!(eqc, 0);
                say!("Equip {eq_name} to Shigeki ({eqc}) for haste");
            }
            ability!(1, 1);
            say!("Activate Shigeki (1G): it returns to your hand (whatever it reveals is a bonus)");
        }
        Zone::Cz => {
            if !st_eq {
                return Ok(false);
            }
            let c = (1 + 2 * g.tax - g.discount()).max(0) + 1;
            pay!(c - 1, 1);
            pay!(eqc, 0);
            ability!(1, 1);
            say!("Cast Shigeki from the command zone ({c}), equip {} ({eqc}), activate it (1G): back to your hand",
                 eq_name);
        }
        Zone::Gy => {
            let mut r: Option<C> = None;
            for &c in &g.hand {
                if cd(c).kind == Kind::Regrowth && g.gift_ok(c) && r.map_or(true, |b| cd(c).cost() < cd(b).cost()) {
                    r = Some(c);
                }
            }
            let r = r.unwrap();
            pay!(g.spell_gen(cd(r)), cd(r).green);
            if let Some(i) = zi(&pieces, r) {
                zone[i] = Z::Gy;
            }
            say!("Cast {} ({}): Shigeki from the graveyard to your hand", nm(r), g.spell_cost(cd(r)));
        }
        Zone::Hand => {}
    }
    // pre-channel: one-shot rituals and in-hand loop pieces
    stage = 1;
    let mut s_sorted = S8::from_slice(s);
    s_sorted.as_mut_slice().sort_by_key(|&u| cd(u).cost());
    for &u in s_sorted.iter() {
        let i = zi(&pieces, u).unwrap();
        let (gc, gr) = ucost(u);
        if zone[i] == Z::Hand
            && (cd(u).kind != Kind::Druid || st_eq || g.creature_haste())
            && can!(gc, gr)
        {
            say!("{} is already in hand: use it now, so the first Channel returns it from the graveyard", nm(u));
            cast_untapper!(u);
            zone[i] = Z::Gy;
        }
    }
    for &u in unt_all {
        if zi(&pieces, u).is_some() || !hand.contains(&u) {
            continue;
        }
        if cd(u).kind == Kind::Druid && !st_eq && !g.creature_haste() {
            continue;
        }
        let (gc, gr) = ucost(u);
        if prod_of!(u) - gc - gr > 0 && can!(gc, gr) {
            say!("(a spare {} in hand is cast once as a ritual; it is not part of the loop)", nm(u));
            cast_untapper!(u);
        }
    }
    for &(r, u) in extras {
        let ri = zi(&pieces, r).unwrap();
        let ui = zi(&pieces, u).unwrap();
        if zone[ri] == Z::Hand
            && zone[ui] == Z::Gy
            && (cd(u).kind != Kind::Druid || st_eq || g.creature_haste())
        {
            let (gc, gr) = ucost(u);
            if can!(g.spell_gen(cd(r)) + gc, cd(r).green + gr) {
                pay!(g.spell_gen(cd(r)), cd(r).green);
                zone[ri] = Z::Gy;
                say!("Cast {} from hand ({}): {} back from the graveyard", nm(r), g.spell_cost(cd(r)), nm(u));
                cast_untapper!(u);
            }
        }
    }
    // Command Zone Channeling opener
    stage = 2;
    let mut czc_k = false;
    let mut czc_eq = false;
    if let Some((a, ck)) = czc {
        czc_k = ck;
        czc_eq = eq_src == Some(Src::Gy);
        let xa = a.len() as i32 + czc_k as i32 + czc_eq as i32;
        ability!(2 * xa, 2);
        for &u in a {
            let i = zi(&pieces, u).unwrap();
            zone[i] = Z::Hand;
        }
        if narr.is_some() {
            let mut got: Vec<&str> = a.iter().map(|&u| nm(u)).collect();
            if czc_k { got.push(nm(kcard.unwrap())); }
            if czc_eq { got.push(nm(eq_card.unwrap())); }
            say!("Opener: Channel Shigeki from hand, X={xa} ({}): return {}; Shigeki goes to the command zone",
                 2 * xa + 2, got.join(", "));
        }
        if czc_k {
            let kc = cd(kcard.unwrap());
            pay!(g.spell_gen(kc), kc.green);
            st_k += 1;
            say!("Cast {} ({})", kc.name, g.spell_cost(kc));
        }
        if czc_eq {
            pay!(cd(eq_card.unwrap()).gen, 0);
            st_eq = true;
            say!("Cast {} ({})", nm(eq_card.unwrap()), cd(eq_card.unwrap()).gen);
        }
        if !st_eq {
            return Ok(false);
        }
        let mut a_sorted = S8::from_slice(a);
        a_sorted.as_mut_slice().sort_by_key(|&u| cd(u).cost());
        for &u in a_sorted.iter() {
            cast_untapper!(u);
            let i = zi(&pieces, u).unwrap();
            zone[i] = Z::Gy;
        }
        let c = (1 + 2 * (g.tax + if sz == Zone::Cz { 1 } else { 0 }) - g.discount()).max(0);
        pay!(c, 1);
        pay!(eqc, 0);
        ability!(1, 1);
        say!("Cast Shigeki from the command zone ({}), equip {} ({eqc}), activate it (1G): back to your hand",
             c + 1, eq_name);
    }
    // two loop iterations
    stage = 3;
    let mut totals = [0i32; 2];
    for it in 0..2 {
        mute = it == 1;
        let x = zone.iter().filter(|&&z| z == Z::Gy).count() as i32;
        let fetch_k = it == 0 && ksrc == Some(Src::Gy) && !czc_k;
        let fetch_eq = it == 0 && eq_src == Some(Src::Gy) && !czc_eq;
        let xx = x + fetch_k as i32 + fetch_eq as i32;
        ability!(2 * xx, 2);
        if narr.is_some() {
            let mut got: Vec<&str> = pieces.iter().zip(zone.iter()).filter(|(_, &z)| z == Z::Gy).map(|(&c, _)| nm(c)).collect();
            if fetch_k { got.push(nm(kcard.unwrap())); }
            if fetch_eq { got.push(nm(eq_card.unwrap())); }
            say!("Round {}: Channel Shigeki, X={xx} ({}): return {} to your hand", it + 1, 2 * xx + 2, got.join(", "));
        }
        for z in zone.as_mut_slice().iter_mut() {
            if *z == Z::Gy {
                *z = Z::Hand;
            }
        }
        if fetch_k {
            let kc = cd(kcard.unwrap());
            pay!(g.spell_gen(kc), kc.green);
            st_k += 1;
            say!("Cast {} ({}); it stays, doubling the Forests from now on", kc.name, g.spell_cost(kc));
        }
        if fetch_eq {
            pay!(cd(eq_card.unwrap()).gen, 0);
            st_eq = true;
            say!("Cast {} ({}); it stays", nm(eq_card.unwrap()), cd(eq_card.unwrap()).gen);
        }
        for &u in s {
            cast_untapper!(u);
            let i = zi(&pieces, u).unwrap();
            zone[i] = Z::Gy;
        }
        for &(r, u) in extras {
            pay!(g.spell_gen(cd(r)), cd(r).green);
            let ri = zi(&pieces, r).unwrap();
            zone[ri] = Z::Gy;
            say!("Cast {} ({}): return {} again", nm(r), g.spell_cost(cd(r)), nm(u));
            cast_untapper!(u);
        }
        pay!(g.spell_gen(cd(r0)), cd(r0).green);
        let i0 = zi(&pieces, r0).unwrap();
        zone[i0] = Z::Gy;
        match r0_druid {
            Some(d) => say!("Cast {} ({}): return Shigeki to your hand, and {} with its second target", nm(r0), g.spell_cost(cd(r0)), nm(d)),
            None => say!("Cast {} ({}): return Shigeki to your hand", nm(r0), g.spell_cost(cd(r0))),
        }
        if let Some(d) = r0_druid {
            cast_untapper!(d);
        }
        totals[it] = pool[0] + pool[1];
        mute = false;
        if it == 0 {
            say!("End of round 1: {} mana left, the loop cards back in the graveyard and Shigeki in hand", totals[0]);
        } else {
            say!("Round 2, the same plays again (Channel X={}): ends with {} mana", x, totals[1]);
        }
    }
    let gift = cd(r0).p.gift_draw || extras.iter().any(|e| cd(e.0).p.gift_draw);
    if totals[1] > totals[0] {
        say!("Each round ends {} mana richer than the one before: repeat for arbitrarily large mana", totals[1] - totals[0]);
    } else if gift && totals[1] == totals[0] {
        let gname = if cd(r0).p.gift_draw { nm(r0) } else { nm(extras.iter().find(|e| cd(e.0).p.gift_draw).unwrap().0) };
        say!("Each round breaks even, so it repeats forever: cast {gname} with the gift promised every round and an opponent draws a card each time: draw them all out");
    }
    Ok(totals[1] > totals[0] || (gift && totals[1] == totals[0]))
}
