//! Card data, exported by Python (shigeki_sim/engine.py) from cards.py: oracle fields + kind + params.
use serde::Deserialize;
use serde_json::Value;

pub type C = u16; // index into Db::cards

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Kind {
    Shigeki, Land, Dork, Arbor, Joraga, Hierarch, Molt, Rock, LandAura, Fetch, Untapper, Druid, Keeper,
    Regrowth, Mill, Shriekhorn, HasteEquip, Tutor, SagaTutor, Cantrip, Body, Blank,
    Medallion, Heartbeat, Orb, ShangChi, Gift,
    Elixir, MoleMan, TopTutor, Dosan, Veil, Mox, Explorer, Burgeoning, Wrenn,
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum What { Basics, Forests, All }

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Target { Any, Green, Permanent, Creature, CreatureLand, Cdc, Season, Enchantment, None }

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Take { Permanent, Land, LandsAll, Choice, Nothing }

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Mode { Traverse, Analyze, Reunion, Archdruid, Rhythm, Evolution, Summons, Pact, Chord, Uncage, Weird, Legend, Gsz, Finale, Natural, None }

/// Card params (cards.py KINDS). Absent keys are 0 / false / None, matching how the Python code tests them
/// (`p.get(...)` truthiness; every present numeric value is non-zero, checked on load).
#[derive(Clone, Debug)]
pub struct Params {
    pub mana: i32,
    pub colorless: bool,
    pub suspend: i32,
    pub bonus: i32,
    pub forest_only: bool,
    pub n: i32,
    pub tapped: bool,
    pub threshold_n: i32,
    pub kicked_n: i32,
    pub to_hand: i32,
    pub alt_sac: bool,
    pub sac_land: bool,
    pub sac_lands: i32,
    pub any_land: bool,
    pub forest_search: bool,
    pub what: What,
    pub target: Target,
    pub slots: i32,
    pub clue: bool,
    pub mill: i32,
    pub take: Take,
    pub spawn: i32,
    pub charges: i32,
    pub equip: i32,
    pub mode: Mode,
    pub extra_land: bool,
    /// Pull Through the Weft: lands returned from the graveyard to the battlefield tapped
    pub land_slots: i32,
    /// Verdant Confluence: modes not spent on regrowth fetch a basic land tapped
    pub fetch_modes: bool,
    /// a rock that makes green (Arcane Signet, the moxen)
    pub green_mana: bool,
    /// Mox Diamond: discard a land (else Chrome Mox: exile a nonland card)
    pub imprint_land: bool,
    /// Icetill Explorer: lands may be played from the graveyard
    pub gy_lands: bool,
    /// modal double-faced card whose back is a green land that enters tapped (Bala Ged Sanctuary)
    pub mdfc_land: bool,
    /// Rofellos's Gift: a regrowth of enchantments (Shigeki included) that needs another green card in hand to reveal
    pub gift: bool,
    /// a regrowth with gift a card (Peerless Recycling): cast every round, it draws the opponents out, so a
    /// break-even loop wins too
    pub gift_draw: bool,
}

pub const T_LAND: u16 = 1;
pub const T_CREATURE: u16 = 2;
pub const T_INSTANT: u16 = 4;
pub const T_SORCERY: u16 = 8;
pub const T_ARTIFACT: u16 = 16;
pub const T_ENCHANTMENT: u16 = 32;
pub const T_KINDRED: u16 = 64;
pub const T_PLANESWALKER: u16 = 128;
pub const T_BATTLE: u16 = 256;

#[derive(Clone, Debug)]
pub struct Card {
    pub uid: i64,
    pub name: String,
    pub name_id: u16,
    pub gen: i32,
    pub green: i32,
    pub mv: i32,
    pub types: u16, // card types that count for delirium (T_*)
    pub subtypes: Vec<String>,
    pub is_land: bool,
    pub is_basic: bool,
    pub is_forest: bool,
    pub is_creature: bool,
    pub is_permanent: bool,
    pub is_green: bool,
    pub landish: bool, // land or LANDISH (counts as a land for mulligans / bottoms)
    pub kind: Kind,
    pub p: Params,
}

impl Card {
    #[inline]
    pub fn cost(&self) -> i32 {
        self.gen + self.green
    }
}

pub struct Db {
    pub cards: Vec<Card>,
    pub deck: Vec<C>,
    pub cmd: C,
}

#[derive(Deserialize)]
pub struct CardJson {
    pub uid: i64,
    pub name: String,
    pub gen: i32,
    pub green: i32,
    pub mv: i32,
    pub types: Vec<String>,
    pub subtypes: Vec<String>,
    pub is_land: bool,
    pub is_basic: bool,
    pub is_forest: bool,
    pub is_creature: bool,
    pub is_permanent: bool,
    pub is_green: bool,
    pub landish: bool,
    pub kind: String,
    pub p: serde_json::Map<String, Value>,
}

fn kind_of(s: &str) -> Kind {
    match s {
        "shigeki" => Kind::Shigeki, "land" => Kind::Land, "dork" => Kind::Dork, "arbor" => Kind::Arbor,
        "joraga" => Kind::Joraga, "hierarch" => Kind::Hierarch, "molt" => Kind::Molt, "rock" => Kind::Rock,
        "land_aura" => Kind::LandAura, "fetch" => Kind::Fetch, "untapper" => Kind::Untapper,
        "druid" => Kind::Druid, "keeper" => Kind::Keeper, "regrowth" => Kind::Regrowth, "mill" => Kind::Mill,
        "shriekhorn" => Kind::Shriekhorn, "haste_equip" => Kind::HasteEquip, "tutor" => Kind::Tutor,
        "saga_tutor" => Kind::SagaTutor, "cantrip" => Kind::Cantrip, "body" => Kind::Body, "blank" => Kind::Blank,
        "medallion" => Kind::Medallion, "heartbeat" => Kind::Heartbeat, "orb" => Kind::Orb,
        "shang_chi" => Kind::ShangChi, "gift" => Kind::Gift,
        "elixir" => Kind::Elixir, "mole_man" => Kind::MoleMan, "top_tutor" => Kind::TopTutor,
        "dosan" => Kind::Dosan, "veil" => Kind::Veil, "mox" => Kind::Mox, "explorer" => Kind::Explorer,
        "burgeoning" => Kind::Burgeoning, "wrenn" => Kind::Wrenn,
        other => panic!("unknown card kind {other}"),
    }
}

fn params(p: &serde_json::Map<String, Value>) -> Params {
    let int = |k: &str| -> i32 {
        match p.get(k) {
            None => 0,
            Some(Value::Bool(b)) => *b as i32,
            Some(v) => v.as_i64().unwrap_or_else(|| panic!("param {k} not an int")) as i32,
        }
    };
    let flag = |k: &str| -> bool { int(k) != 0 };
    let s = |k: &str| -> Option<String> { p.get(k).and_then(|v| v.as_str()).map(|x| x.to_string()) };
    for (k, v) in p.iter() {
        let known = matches!(k.as_str(), "mana" | "colorless" | "suspend" | "bonus" | "forest_only" | "n" | "tapped" | "threshold_n"
            | "kicked_n" | "to_hand" | "alt_sac" | "sac_land" | "sac_lands" | "any_land" | "forest_search" | "what" | "target" | "slots" | "clue" | "mill"
            | "take" | "spawn" | "charges" | "equip" | "mode" | "extra_land" | "land_slots" | "fetch_modes" | "green_mana" | "imprint_land"
            | "gy_lands" | "mdfc_land" | "gift" | "gift_draw");
        assert!(known, "unknown card param {k}");
        // a 0 used to mean "absent" in Python's truthiness checks; equip is only ever used as a cost (Lightning
        // Greaves: equip {0})
        if let (Value::Number(_), false) = (v, k == "equip") {
            assert!(v.as_i64() != Some(0), "param {k} is 0: truthiness would differ");
        }
    }
    Params {
        mana: int("mana"),
        colorless: flag("colorless"),
        suspend: int("suspend"),
        bonus: int("bonus"),
        forest_only: flag("forest_only"),
        n: int("n"),
        tapped: flag("tapped"),
        threshold_n: int("threshold_n"),
        kicked_n: int("kicked_n"),
        to_hand: int("to_hand"),
        alt_sac: flag("alt_sac"),
        sac_land: flag("sac_land"),
        sac_lands: int("sac_lands"),
        any_land: flag("any_land"),
        forest_search: flag("forest_search"),
        what: match s("what").as_deref() {
            Some("basics") => What::Basics,
            Some("forests") => What::Forests,
            Some("all") | None => What::All,
            Some(o) => panic!("what={o}"),
        },
        target: match s("target").as_deref() {
            Some("any") => Target::Any,
            Some("green") => Target::Green,
            Some("permanent") => Target::Permanent,
            Some("creature") => Target::Creature,
            Some("creature_land") => Target::CreatureLand,
            Some("cdc") => Target::Cdc,
            Some("season") => Target::Season,
            Some("enchantment") => Target::Enchantment,
            None => Target::None,
            Some(o) => panic!("target={o}"),
        },
        slots: if p.contains_key("slots") { int("slots") } else { 1 },
        clue: flag("clue"),
        mill: int("mill"),
        take: match s("take").as_deref() {
            Some("land") => Take::Land,
            Some("lands_all") => Take::LandsAll,
            Some("choice") => Take::Choice,
            Some("none") => Take::Nothing,
            Some("permanent") | None => Take::Permanent,
            Some(o) => panic!("take={o}"),
        },
        spawn: int("spawn"),
        charges: int("charges"),
        equip: int("equip"),
        mode: match s("mode").as_deref() {
            Some("traverse") => Mode::Traverse,
            Some("analyze") => Mode::Analyze,
            Some("reunion") => Mode::Reunion,
            Some("archdruid") => Mode::Archdruid,
            Some("rhythm") => Mode::Rhythm,
            Some("evolution") => Mode::Evolution,
            Some("summons") => Mode::Summons,
            Some("pact") => Mode::Pact,
            Some("chord") => Mode::Chord,
            Some("uncage") => Mode::Uncage,
            Some("weird") => Mode::Weird,
            Some("legend") => Mode::Legend,
            Some("gsz") => Mode::Gsz,
            Some("finale") => Mode::Finale,
            Some("natural") => Mode::Natural,
            None => Mode::None,
            Some(o) => panic!("mode={o}"),
        },
        extra_land: flag("extra_land"),
        land_slots: int("land_slots"),
        fetch_modes: flag("fetch_modes"),
        green_mana: flag("green_mana"),
        imprint_land: flag("imprint_land"),
        gy_lands: flag("gy_lands"),
        mdfc_land: flag("mdfc_land"),
        gift: flag("gift"),
        gift_draw: flag("gift_draw"),
    }
}

impl Db {
    /// deck: the 99 in decklist order; the commander gets the last index.
    pub fn from_json(deck: Vec<CardJson>, cmd: CardJson) -> Db {
        let mut names: Vec<String> = Vec::new();
        let mut cards = Vec::new();
        let n_deck = deck.len();
        for cj in deck.into_iter().chain(std::iter::once(cmd)) {
            let name_id = match names.iter().position(|n| *n == cj.name) {
                Some(i) => i as u16,
                None => {
                    names.push(cj.name.clone());
                    (names.len() - 1) as u16
                }
            };
            let mut types = 0u16;
            for t in &cj.types {
                types |= match t.as_str() {
                    "Land" => T_LAND, "Creature" => T_CREATURE, "Instant" => T_INSTANT, "Sorcery" => T_SORCERY,
                    "Artifact" => T_ARTIFACT, "Enchantment" => T_ENCHANTMENT, "Kindred" => T_KINDRED,
                    "Planeswalker" => T_PLANESWALKER, "Battle" => T_BATTLE, _ => 0,
                };
            }
            cards.push(Card {
                uid: cj.uid,
                name: cj.name,
                name_id,
                gen: cj.gen,
                green: cj.green,
                mv: cj.mv,
                types,
                subtypes: cj.subtypes,
                is_land: cj.is_land,
                is_basic: cj.is_basic,
                is_forest: cj.is_forest,
                is_creature: cj.is_creature,
                is_permanent: cj.is_permanent,
                is_green: cj.is_green,
                landish: cj.landish,
                kind: kind_of(&cj.kind),
                p: params(&cj.p),
            });
        }
        Db { deck: (0..n_deck as u16).collect(), cmd: n_deck as u16, cards }
    }
}
