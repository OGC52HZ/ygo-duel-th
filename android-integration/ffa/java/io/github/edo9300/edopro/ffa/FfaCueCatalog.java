// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.edo9300.edopro.ffa;

/** Public native cue IDs; names match the optional legacy voice directory. */
public final class FfaCueCatalog {
    private FfaCueCatalog(){}
    private static final String[] NAMES={
        "duel_start","nextturn","phase_dp","phase_sp","phase_m1","phase_bp","phase_m2","phase_ep",
        "normal_summon","special_summon","flip_summon","activate_effect","chain_link","resolve_chain","chain_end","chain_negated",
        "draw_card","take_damage","recover_lp","pay_lp_cost","attack","attack_negated","set_card","change_position",
        "shuffle_deck","shuffle_hand","shuffle_extra","coin_toss","dice_roll","equip_card","add_counter","remove_counter",
        "damage_step_start","damage_step_end","duel_win"
    };
    private static final String[] STOCK={
        null,"nextturn","phase","phase","phase","phase","phase","phase",
        "summon","specialsummon","flip","activate","activate",null,null,null,
        "draw","damage","gainlp","damage","attack",null,"set","flip",
        "shuffle","shuffle","shuffle","coinflip","diceroll","equip","addcounter","removecounter",
        null,null,null
    };
    public static int count(){return NAMES.length;}
    public static String name(int id,int actor,int viewer){
        if(id<0||id>=NAMES.length)return null;
        if(id==1)return actor==viewer?"nextturn":"opponent_turn";
        if(id==34)return actor<0?"duel_draw":actor==viewer?"duel_win":"duel_lose";
        return NAMES[id];
    }
    public static String stock(int id){return id>=0&&id<STOCK.length?STOCK[id]:null;}
    public static boolean sided(int id){return id==8||id==9||id==10||id==11||(id>=16&&id<=20)||(id>=22&&id<=31);}
}
