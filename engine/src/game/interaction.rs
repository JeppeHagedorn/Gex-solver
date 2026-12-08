//! Opponents (`--pod`): three opponents interact at rates set per pod level (Python: shigeki_sim/interaction.py).
//! Nothing here runs without `Opts::inter`, and nothing draws a random number then, so goldfish games are unchanged.
//!
//! On our turn: opponents may hold a counterspell, a Stifle-like ability counter or instant removal, rolled at the
//! start of the turn. They counter key permanents as we cast them (applied at the end of the turn), and answer the
//! combo when it is declared: counter its untapper or Shigeki regrowth, Stifle Shigeki's Channel, or kill a creature
//! piece; the pilot then looks for another line with what is left. Dosan the Falling Leaf stops all of it; Veil of
//! Summer (cast in response) stops counters and blue/black removal.
//!
//! Removal destroys, exiles, bounces or is an edict (rates in the config); Shigeki on the battlefield can be hit.
//! On their turns: targeted removal on our best permanent, board wipes, graveyard hate, discard, mill, combat damage
//! (life 40; Spore Frog, Elephant Grass, Glacial Chasm help) and must-answer permanents: Rest in Peace, Rule of Law,
//! Liesa (lose life on each spell), Cursed Totem, Null Rod, Thalia. While one is out, the combos it stops don't count;
//! the pilot answers it with Beast Within, Wear Down, Voracious Varmint, Lizard, Ominous Cemetery or All Is Dust.
use super::*;

#[derive(Clone, Debug, serde::Deserialize)]
#[serde(default)]
pub struct InterCfg {
    pub opponents: usize,
    /// chances per opponent per turn cycle (their turn: removal, wipe, gy_hate, discard, mill, threat;
    /// held up during our turn: counter, stifle, instant_removal)
    pub removal: f64,
    pub wipe: f64,
    pub gy_hate: f64,
    pub discard: f64,
    pub mill: f64,
    pub threat: f64,
    pub counter: f64,
    pub stifle: f64,
    pub instant_removal: f64,
    /// combat damage each opponent deals per turn from `damage_from` on (growing by a quarter each turn)
    pub damage: f64,
    pub damage_from: i32,
    /// chance an opponent attacks us on a given turn (the damage when they do is `damage / attack`, times their
    /// board's strength this game, 0.5-1.5, and a 0.5-1.5 swing per attack: lumpy, same mean)
    pub attack: f64,
    pub life: i32,
    /// how removal removes (the rest destroys: dies, -X/-X): spot removal exiles / bounces / is an edict (we
    /// sacrifice our least valuable creature, tokens first); wipes exile (Farewell, half the time our graveyard
    /// too) / bounce (overloaded Cyclonic Rift). Instant removal at the combo uses the spot split.
    pub removal_exile: f64,
    pub removal_bounce: f64,
    pub removal_edict: f64,
    pub wipe_exile: f64,
    pub wipe_bounce: f64,
}

impl Default for InterCfg {
    fn default() -> Self {
        InterCfg {
            opponents: 3, removal: 0.0, wipe: 0.0, gy_hate: 0.0, discard: 0.0, mill: 0.0, threat: 0.0, counter: 0.0,
            stifle: 0.0, instant_removal: 0.0, damage: 0.0, damage_from: 4, attack: 1.0, life: 40, removal_exile: 0.0,
            removal_bounce: 0.0, removal_edict: 0.0, wipe_exile: 0.0, wipe_bounce: 0.0,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Threat {
    RestInPeace,
    RuleOfLaw,
    Liesa,
    CursedTotem,
    NullRod,
    Thalia,
}

impl Threat {
    pub fn name(self) -> &'static str {
        match self {
            Threat::RestInPeace => "Rest in Peace",
            Threat::RuleOfLaw => "Rule of Law",
            Threat::Liesa => "Liesa, Shroud of Dusk",
            Threat::CursedTotem => "Cursed Totem",
            Threat::NullRod => "Null Rod",
            Threat::Thalia => "Thalia, Guardian of Thraben",
        }
    }
    pub fn from_name(n: &str) -> Option<Threat> {
        [Threat::RestInPeace, Threat::RuleOfLaw, Threat::Liesa, Threat::CursedTotem, Threat::NullRod, Threat::Thalia]
            .into_iter().find(|t| t.name() == n)
    }
    fn creature(self) -> bool {
        matches!(self, Threat::Liesa | Threat::Thalia)
    }
    fn colored(self) -> bool {
        !matches!(self, Threat::CursedTotem | Threat::NullRod)
    }
}

#[derive(Clone, Debug, Default)]
pub struct OppState {
    pub threats: Vec<Threat>,
    /// per opponent, held up this turn: counterspell, ability counter, instant removal
    held: Vec<[bool; 3]>,
    veil: bool,
    pub block_logged: bool,
    /// nonland permanents on the battlefield at the start of our turn (to find what we cast this turn)
    start: Vec<C>,
    pub stats: [i32; 8], // counters, stifles, instant removals, removals, wipes, gy hate, threats, combat losses
    /// each opponent's board strength this game (drawn on their first attack)
    power: Vec<f64>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Rm {
    Destroy,
    Exile,
    Bounce,
    Edict,
}

impl Rm {
    fn verb(self) -> &'static str {
        match self {
            Rm::Destroy => "destroys",
            Rm::Exile => "exiles",
            Rm::Bounce => "bounces",
            Rm::Edict => "edict: we sacrifice",
        }
    }
}

/// What a removal spell aims at: a card on the battlefield, or Shigeki.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Tgt {
    Card(C),
    Shigeki,
}

/// Shigeki on the battlefield, to opponents
const SHIGEKI_SCORE: i32 = 40;

const COUNTER: usize = 0;
const STIFLE: usize = 1;
const REMOVAL: usize = 2;

impl Game {
    fn cfg(&self) -> Option<&'static InterCfg> {
        self.opts.inter.as_ref()
    }

    fn roll(&mut self, p: f64) -> bool {
        p > 0.0 && self.rng().random() < p
    }

    /// How much an opponent wants this card gone.
    pub fn threat_score(&self, c: C) -> i32 {
        match self.cd(c).kind {
            Kind::Druid => 100,
            Kind::ShangChi => 90,
            Kind::Keeper => 85,
            Kind::Dosan => 80,
            Kind::HasteEquip => 70,
            Kind::Elixir => 60,
            Kind::Rock | Kind::Mox => 55,
            Kind::Medallion | Kind::Heartbeat => 50,
            Kind::Joraga => 45,
            Kind::Dork | Kind::Arbor | Kind::Hierarch => 35,
            Kind::Explorer | Kind::Wrenn => 30,
            Kind::Molt | Kind::Gift => 20,
            _ => 5,
        }
    }

    fn dosan_out(&self) -> bool {
        self.creatures.iter().any(|p| p.card.map_or(false, |c| self.cd(c).kind == Kind::Dosan))
    }

    fn on_bf(&self, name: &str) -> bool {
        self.creatures.iter().chain(&self.enchantments).chain(&self.artifacts).chain(&self.lands)
            .any(|p| p.card.map_or(false, |c| self.cd(c).name == name))
    }

    fn nonland_bf(&self) -> Vec<C> {
        self.creatures.iter().chain(&self.artifacts).chain(&self.enchantments).filter_map(|p| p.card).collect()
    }

    fn spot_mode(&mut self, cfg: &InterCfg) -> Rm {
        let x = self.rng().random();
        if x < cfg.removal_exile {
            Rm::Exile
        } else if x < cfg.removal_exile + cfg.removal_bounce {
            Rm::Bounce
        } else if x < cfg.removal_exile + cfg.removal_bounce + cfg.removal_edict {
            Rm::Edict
        } else {
            Rm::Destroy
        }
    }

    fn tgt_name(&self, t: Tgt) -> String {
        match t {
            Tgt::Card(c) => self.cd(c).name.clone(),
            Tgt::Shigeki => self.cd(self.cmd).name.clone(),
        }
    }

    /// Shigeki leaves the battlefield: bounced to hand; else the command zone (to the graveyard instead when it
    /// died and a regrowth in hand can bring it back, as after its own Channel).
    fn shigeki_leaves(&mut self, how: Rm) {
        let cmd = self.cd(self.cmd);
        self.sz = match how {
            Rm::Bounce => Zone::Hand,
            Rm::Exile => Zone::Cz,
            _ if self.hand.iter().any(|&c| self.cd(c).kind == Kind::Regrowth && regrowth_ok(self.cd(c), cmd)) => Zone::Gy,
            _ => Zone::Cz,
        };
        self.s_sick = false;
        self.s_hasted = false;
    }

    /// Edict: our least valuable creature (tokens first; Shigeki counts). None: we control no creature.
    fn edict_victim(&self) -> Option<Option<Tgt>> {
        if self.creatures.iter().any(|p| p.card.is_none()) {
            return Some(None); // a token: nothing of ours is lost
        }
        let best = self.creatures.iter().filter_map(|p| p.card).map(|c| (self.threat_score(c), Tgt::Card(c)))
            .chain((self.sz == Zone::Bf).then_some((SHIGEKI_SCORE, Tgt::Shigeki)))
            .min_by_key(|x| x.0)?;
        Some(Some(best.1))
    }

    /// Remove a target from the battlefield, `how`. Edicts are resolved by the caller (victim chosen first).
    fn remove_tgt(&mut self, t: Tgt, how: Rm) {
        match t {
            Tgt::Shigeki => self.shigeki_leaves(how),
            Tgt::Card(c) => {
                self.remove_perm(c);
                match how {
                    Rm::Exile => self.exile.push(c),
                    Rm::Bounce => self.hand.push(c),
                    _ => self.gy.push(c),
                }
            }
        }
    }

    /// One removal spell at `t` (or an edict): returns what it took, for the log.
    fn removal_spell(&mut self, t: Tgt, how: Rm) -> String {
        if how == Rm::Edict {
            return match self.edict_victim() {
                Some(Some(v)) => {
                    self.remove_tgt(v, Rm::Edict);
                    format!("edict: we sacrifice {}", self.tgt_name(v))
                }
                Some(None) => {
                    let i = self.creatures.iter().position(|p| p.card.is_none()).unwrap();
                    self.creatures.remove(i);
                    "edict: we sacrifice a token".to_string()
                }
                None => "edict: nothing to sacrifice".to_string(),
            };
        }
        self.remove_tgt(t, how);
        format!("{} {}", how.verb(), self.tgt_name(t))
    }

    /// Start of our turn: what each opponent holds up, and what is already on the battlefield.
    pub(super) fn opp_begin_turn(&mut self) {
        let cfg = match self.cfg() {
            Some(c) => c,
            None => return,
        };
        self.opp.veil = false;
        self.opp.block_logged = false;
        self.opp.held.clear();
        for _ in 0..cfg.opponents {
            let h = [self.roll(cfg.counter), self.roll(cfg.stifle), self.roll(cfg.instant_removal)];
            self.opp.held.push(h);
        }
        self.opp.start = self.nonland_bf();
        if self.opp.threats.contains(&Threat::RestInPeace) {
            self.rip_exile();
        }
    }

    fn rip_exile(&mut self) {
        if self.gy.is_empty() && self.sz != Zone::Gy {
            return;
        }
        let g = std::mem::take(&mut self.gy);
        self.exile.extend_from_slice(&g);
        if self.sz == Zone::Gy {
            self.sz = Zone::Cz;
        }
    }

    /// A combo the opponents' permanents stop, and why.
    pub(super) fn threat_blocks(&self, r: &ComboRes) -> Option<&'static str> {
        for &t in &self.opp.threats {
            let blocked = match t {
                Threat::RestInPeace | Threat::RuleOfLaw | Threat::Liesa => true,
                Threat::CursedTotem => r.untappers.iter().any(|u| u == "Llanowar Druid"),
                Threat::NullRod => r.equipment.is_some(),
                Threat::Thalia => {
                    let spells = r.untappers.iter().filter(|u| *u != "Llanowar Druid").count() as i32 + 1
                        + r.extra_regrowths.iter().filter(|e| !e.ends_with("(2nd slot)")).count() as i32;
                    r.net_per_loop - spells <= 0
                }
            };
            if blocked {
                return Some(t.name());
            }
        }
        None
    }

    pub(super) fn totem(&self) -> bool {
        self.opp.threats.contains(&Threat::CursedTotem)
    }

    pub(super) fn null_rod(&self) -> bool {
        self.opp.threats.contains(&Threat::NullRod)
    }

    fn pay_upto(&mut self, n: i32) {
        let mut n = n;
        let c = self.pool_c.min(n);
        self.pool_c -= c;
        n -= c;
        let g = self.pool_g.min(n);
        self.pool_g -= g;
        n -= g;
        self.spawns -= self.spawns.min(n);
    }

    fn find_named(zone: &[C], g: &Game, name: &str) -> Option<C> {
        zone.iter().copied().find(|&c| g.cd(c).name == name)
    }

    /// The combo was found: opponents answer it. Returns true when it was disrupted (state changed: try again).
    pub(super) fn opp_respond(&mut self, r: &ComboRes) -> bool {
        if self.cfg().is_none() || self.dosan_out() {
            return false;
        }
        for o in 0..self.opp.held.len() {
            let h = self.opp.held[o];
            // the creature pieces of this line on the battlefield
            let mut creature: Option<usize> = None;
            for (i, p) in self.creatures.iter().enumerate() {
                if let Some(c) = p.card {
                    let k = self.cd(c).kind;
                    let used = (k == Kind::Druid && r.untappers.iter().any(|u| u == &self.cd(c).name))
                        || k == Kind::ShangChi
                        || (k == Kind::Keeper && r.keeper.as_deref() == Some("on battlefield"));
                    if used && creature.map_or(true, |j| self.threat_score(c) > self.threat_score(self.creatures[j].card.unwrap())) {
                        creature = Some(i);
                    }
                }
            }
            let kind = if h[REMOVAL] && creature.is_some() {
                REMOVAL
            } else if h[STIFLE] {
                STIFLE
            } else if h[COUNTER] {
                COUNTER
            } else {
                continue;
            };
            self.opp.held[o][kind] = false;
            // Veil of Summer: counters can't counter, blue / black removal can't target (about 7 in 10)
            let veil_stops = kind == COUNTER || (kind == REMOVAL && self.rng().random() < 0.7);
            if veil_stops && !self.opp.veil {
                if let Some(v) = self.hand.iter().copied().find(|&c| self.cd(c).kind == Kind::Veil) {
                    if self.can_pay(0, 1) {
                        remove_first(&mut self.hand, v);
                        self.pay(0, 1);
                        self.gy.push(v);
                        self.opp.veil = true;
                        lg!(self, "opponent {} responds; Veil of Summer in response", o + 1);
                    }
                }
            }
            if veil_stops && self.opp.veil {
                continue;
            }
            match kind {
                REMOVAL => {
                    let c = self.creatures[creature.unwrap()].card.unwrap();
                    let cfg = self.cfg().unwrap();
                    let how = self.spot_mode(cfg);
                    let what = self.removal_spell(Tgt::Card(c), how);
                    self.opp.stats[2] += 1;
                    lg!(self, "opponent {} in response to the combo: {}", o + 1, what);
                }
                STIFLE => {
                    let k = r.untappers.len() as i32 + 1 + r.extra_regrowths.len() as i32;
                    self.pay_upto(2 + 2 * k);
                    if self.sz == Zone::Hand {
                        self.sz = Zone::Gy;
                    }
                    self.opp.stats[1] += 1;
                    lg!(self, "opponent {} counters Shigeki's Channel (Stifle): Shigeki in the graveyard, the mana is spent", o + 1);
                }
                _ => {
                    // counter the untapper spell (else the Shigeki regrowth): to the graveyard, its mana spent
                    let target = r.untappers.iter().filter(|u| *u != "Llanowar Druid").cloned()
                        .chain(std::iter::once(r.shigeki_regrowth.clone()))
                        .find_map(|n| Self::find_named(&self.hand, self, &n).or_else(|| Self::find_named(&self.gy, self, &n)));
                    let t = match target {
                        Some(t) => t,
                        None => continue,
                    };
                    let cost = self.spell_gen(self.cd(t)) + self.cd(t).green;
                    self.pay_upto(cost);
                    if self.hand.contains(&t) {
                        remove_first(&mut self.hand, t);
                        self.gy.push(t);
                    } else {
                        self.pay_upto(4); // Channel already paid to bring it back
                    }
                    self.opp.stats[0] += 1;
                    lg!(self, "opponent {} counters {}", o + 1, self.cd(t).name);
                }
            }
            return true;
        }
        false
    }

    /// End of our turn: key permanents cast this turn may have been countered; then the opponents' turns.
    pub(super) fn opp_end_turn(&mut self) {
        let cfg = match self.cfg() {
            Some(c) => c,
            None => return,
        };
        // counters on what we cast this turn (applied now; its mana this turn was already used)
        if !self.dosan_out() {
            let start = std::mem::take(&mut self.opp.start);
            let mut new: Vec<C> = self.nonland_bf().into_iter().filter(|c| !start.contains(c) && self.threat_score(*c) >= 50).collect();
            new.sort_by_key(|&c| -self.threat_score(c));
            for c in new {
                let o = match self.opp.held.iter().position(|h| h[COUNTER]) {
                    Some(o) => o,
                    None => break,
                };
                if self.opp.veil || !self.roll(0.8) {
                    continue;
                }
                self.opp.held[o][COUNTER] = false;
                self.remove_perm(c);
                self.gy.push(c);
                self.opp.stats[0] += 1;
                lg!(self, "opponent {} counters {}", o + 1, self.cd(c).name);
            }
        }
        for o in 0..cfg.opponents {
            if self.roll(cfg.removal) {
                let best = self.nonland_bf().into_iter().filter(|&c| self.threat_score(c) >= 30)
                    .map(|c| (self.threat_score(c), Tgt::Card(c)))
                    .chain((self.sz == Zone::Bf).then_some((SHIGEKI_SCORE, Tgt::Shigeki)))
                    .max_by_key(|x| x.0);
                if let Some((_, t)) = best {
                    let how = self.spot_mode(cfg);
                    let what = self.removal_spell(t, how);
                    self.opp.stats[3] += 1;
                    lg!(self, "opponent {}: removal, {}", o + 1, what);
                }
            }
            if self.roll(cfg.wipe) {
                let x = self.rng().random();
                let how = if x < cfg.wipe_exile { Rm::Exile } else if x < cfg.wipe_exile + cfg.wipe_bounce { Rm::Bounce } else { Rm::Destroy };
                // a destroy wipe hits only creatures 3 times in 4; Farewell and Cyclonic Rift take everything
                let all = how != Rm::Destroy || self.rng().random() < 0.25;
                let mut gone: Vec<C> = self.creatures.iter().filter_map(|p| p.card).collect();
                self.creatures.clear();
                if all {
                    gone.extend(self.artifacts.iter().chain(&self.enchantments).filter_map(|p| p.card));
                    self.artifacts.clear();
                    self.enchantments.clear();
                }
                match how {
                    Rm::Exile => self.exile.extend_from_slice(&gone),
                    Rm::Bounce => self.hand.extend_from_slice(&gone),
                    _ => self.gy.extend_from_slice(&gone),
                }
                if self.sz == Zone::Bf {
                    self.shigeki_leaves(how);
                }
                let mut gy_too = "";
                if how == Rm::Exile && self.rng().random() < 0.5 {
                    self.rip_exile();
                    gy_too = " and our graveyard";
                }
                self.opp.stats[4] += 1;
                let what = match how {
                    Rm::Exile => "exile",
                    Rm::Bounce => "bounce",
                    _ => "destroy",
                };
                lg!(self, "opponent {}: board wipe ({} all {}{})", o + 1, what,
                    if all { "nonland permanents" } else { "creatures" }, gy_too);
            }
            if self.roll(cfg.gy_hate) {
                if self.rng().random() < 0.75 {
                    let n = self.gy.len();
                    self.rip_exile();
                    lg!(self, "opponent {}: graveyard hate exiles our graveyard ({} cards)", o + 1, n);
                } else if let Some(c) = self.gy.iter().copied().max_by_key(|&c| self.want_score(c)) {
                    remove_first(&mut self.gy, c);
                    self.exile.push(c);
                    lg!(self, "opponent {}: graveyard hate exiles {}", o + 1, self.cd(c).name);
                }
                self.opp.stats[5] += 1;
            }
            if self.roll(cfg.discard) && !self.hand.is_empty() {
                let i = (self.rng().random() * self.hand.len() as f64) as usize;
                let c = self.hand.remove(i.min(self.hand.len() - 1));
                self.gy.push(c);
                lg!(self, "opponent {}: discard, {}", o + 1, self.cd(c).name);
            }
            if self.roll(cfg.mill) {
                let m = self.mill(6);
                self.gy.extend_from_slice(&m);
                lg!(self, "opponent {}: mills us, {}", o + 1, self.names(&m));
            }
            if self.roll(cfg.threat) {
                const ALL: [(Threat, f64); 6] = [(Threat::RestInPeace, 2.0), (Threat::RuleOfLaw, 1.0), (Threat::Liesa, 1.0),
                    (Threat::CursedTotem, 1.0), (Threat::NullRod, 1.0), (Threat::Thalia, 2.0)];
                let open: Vec<(Threat, f64)> = ALL.iter().copied().filter(|t| !self.opp.threats.contains(&t.0)).collect();
                let total: f64 = open.iter().map(|t| t.1).sum();
                if total > 0.0 {
                    let mut x = self.rng().random() * total;
                    let mut pick = open[open.len() - 1].0;
                    for t in &open {
                        if x < t.1 {
                            pick = t.0;
                            break;
                        }
                        x -= t.1;
                    }
                    self.opp.threats.push(pick);
                    if pick == Threat::RestInPeace {
                        self.rip_exile();
                    }
                    self.opp.stats[6] += 1;
                    lg!(self, "opponent {} casts {}", o + 1, pick.name());
                }
            }
            if cfg.damage > 0.0 && self.turn >= cfg.damage_from {
                while self.opp.power.len() <= o {
                    let f = 0.5 + self.rng().random();
                    self.opp.power.push(f);
                }
                let attack = cfg.attack.clamp(0.01, 1.0);
                if !self.roll(attack) {
                    continue;
                }
                let swing = 0.5 + self.rng().random();
                let mean = cfg.damage * (1.0 + 0.25 * (self.turn - cfg.damage_from) as f64);
                let mut dmg = (mean / attack * self.opp.power[o] * swing).round() as i32;
                if self.on_bf("Glacial Chasm") {
                    dmg = 0;
                } else if self.on_bf("Elephant Grass") {
                    dmg = (dmg as f64 * 0.3).round() as i32;
                }
                if dmg > 0 && (dmg >= self.life || dmg >= 10) {
                    if let Some(i) = self.creatures.iter().position(|p| p.card.map_or(false, |c| self.cd(c).name == "Spore Frog")) {
                        let c = self.creatures.remove(i).card.unwrap();
                        self.gy.push(c);
                        lg!(self, "Spore Frog: prevent opponent {}'s combat damage ({})", o + 1, dmg);
                        dmg = 0;
                    }
                }
                if dmg > 0 {
                    self.life -= dmg;
                    lg!(self, "opponent {} attacks: {} damage, life {}", o + 1, dmg, self.life);
                    if self.life <= 0 {
                        self.lost = true;
                        self.opp.stats[7] += 1;
                        lg!(self, "lose: combat damage");
                        return;
                    }
                }
            }
        }
    }

    fn remove_perm(&mut self, c: C) {
        for zone in [&mut self.creatures, &mut self.artifacts, &mut self.enchantments] {
            if let Some(i) = zone.iter().position(|p| p.card == Some(c)) {
                zone.remove(i);
                return;
            }
        }
    }

    /// Main-phase play (highest priority): answer a must-answer permanent, or set up a fog when the damage is high.
    pub(super) fn a_answer(&mut self) -> bool {
        if self.cfg().is_none() {
            return false;
        }
        if let Some(&t) = self.opp.threats.first() {
            // cheapest answer that hits it: Beast Within (any), Wear Down / Voracious Varmint (artifact or
            // enchantment), Lizard / Ominous Cemetery (creature), All Is Dust (colored; our colored permanents too)
            let mut opts: Vec<(i32, C, &str)> = Vec::new();
            for &c in self.hand.iter() {
                let cc = self.cd(c);
                let ok = match cc.name.as_str() {
                    "Beast Within" => true,
                    "Wear Down" | "Voracious Varmint" => !t.creature(),
                    "Lizard, Connors's Curse" => t.creature(),
                    "All Is Dust" => t.colored(),
                    _ => false,
                };
                if ok && self.can_pay(self.spell_gen(cc) + if cc.name == "Voracious Varmint" { 1 } else { 0 }, cc.green) {
                    let rank = if cc.name == "All Is Dust" { 100 } else { self.spell_gen(cc) + cc.green };
                    opts.push((rank, c, "hand"));
                }
            }
            for p in self.creatures.iter() {
                if let Some(c) = p.card {
                    if self.cd(c).name == "Voracious Varmint" && !t.creature() && self.can_pay(1, 0) {
                        opts.push((1, c, "bf"));
                    }
                }
            }
            if t.creature() && self.on_bf("Ominous Cemetery") && self.can_pay(5, 0) {
                if let Some(p) = self.lands.iter().find(|p| p.card.map_or(false, |c| self.cd(c).name == "Ominous Cemetery")) {
                    opts.push((5, p.card.unwrap(), "land"));
                }
            }
            opts.sort_by_key(|o| o.0);
            if let Some(&(_, c, from)) = opts.first() {
                let cc = self.cd(c);
                match from {
                    "hand" => {
                        remove_first(&mut self.hand, c);
                        self.pay(self.spell_gen(cc), cc.green);
                        if cc.name == "Voracious Varmint" {
                            self.pay(1, 0);
                        }
                        self.gy.push(c);
                        if cc.name == "All Is Dust" {
                            // every colored permanent we control goes too (Shigeki to the command zone)
                            let gone: Vec<C> = self.creatures.iter().chain(&self.enchantments).chain(&self.artifacts)
                                .filter_map(|p| p.card).filter(|&x| self.cd(x).is_green).collect();
                            for x in gone {
                                self.remove_perm(x);
                                self.gy.push(x);
                            }
                            if self.sz == Zone::Bf {
                                self.sz = Zone::Cz;
                            }
                            for l in self.lands.iter_mut() {
                                l.bonus = 0; // the land auras
                            }
                            self.opp.threats.retain(|x| !x.colored());
                            lg!(self, "cast All Is Dust: every colored permanent is sacrificed, {} among them", t.name());
                            return true;
                        }
                    }
                    "bf" => {
                        self.pay(1, 0);
                        self.remove_perm(c);
                        self.gy.push(c);
                    }
                    _ => {
                        self.pay(5, 0);
                        let i = self.lands.iter().position(|p| p.card == Some(c)).unwrap();
                        self.lands.remove(i);
                        self.exile.push(c);
                    }
                }
                self.opp.threats.retain(|&x| x != t);
                lg!(self, "answer {} with {}", t.name(), cc.name);
                return true;
            }
        }
        // fogs: cast Elephant Grass / Spore Frog when opponents deal damage and it is cheap to have
        let cfg = self.cfg().unwrap();
        if cfg.damage > 0.0 && self.turn + 1 >= cfg.damage_from {
            for name in ["Elephant Grass", "Spore Frog"] {
                if self.on_bf(name) {
                    continue;
                }
                if let Some(c) = self.hand.iter().copied().find(|&c| self.cd(c).name == name) {
                    let cc = self.cd(c);
                    if self.can_pay(self.spell_gen(cc), cc.green) && self.leaves_reserve(self.spell_gen(cc), cc.green, 0) {
                        remove_first(&mut self.hand, c);
                        self.pay(self.spell_gen(cc), cc.green);
                        if cc.is_creature {
                            self.creatures.push(Perm::new(c, true));
                        } else {
                            self.enchantments.push(Perm::new(c, false));
                        }
                        lg!(self, "cast {} (against combat damage)", cc.name);
                        return true;
                    }
                }
            }
        }
        false
    }

    /// Dosan before going off, when the combo still starts after paying for it (no Dosan out, opponents interact).
    pub(super) fn opp_protect_first(&mut self) -> bool {
        if self.cfg().is_none() || self.dosan_out() {
            return false;
        }
        let c = match self.hand.iter().copied().find(|&c| self.cd(c).kind == Kind::Dosan) {
            Some(c) => c,
            None => return false,
        };
        let mut probe = self.clone_game();
        probe.quiet = true;
        if !probe.m_cast(c) || find_combo(&probe).is_none() {
            return false;
        }
        self.m_cast(c);
        lg!(self, "cast Dosan the Falling Leaf before going off (opponents can't respond on our turn)");
        true
    }
}
