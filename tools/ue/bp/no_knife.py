"""The knife is out of the game (user's request, 2026-11-11): its level actor is deleted, G cycles fists / pistol / rifle (bp/aim.py
GunTick, which also turns a saved knife into fists), and Equip no longer touches the knife. KnifeView is emptied. The knife clips and
MM_Knife_Hold stay on disk but nothing can play them (KnifeHold and Melee's knife combo need Weapon 3).
Run: python tools/ue/mcpcall.py --script tools/ue/bp/no_knife.py"""
import json
BT = 'editor_toolset.toolsets.blueprint.BlueprintTools.'
BP = {'refPath': '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector'}
P = '/Game/Reclaimed/Blueprints/BP_GameDirector.BP_GameDirector:'
AI = '(Components|SkeletalMesh|GetAnimInstance :self (Class|Character|GetMesh :self (Game|GetPlayerCharacter 0)))'
FN = {}
FN['Equip'] = '''(fn Equip (W)
  (CallFunction|FindHeroBody)
  (Variables|Default|SetWeapon W)
  (Rendering|SetActorHiddenInGame :self (Variables|Default|GetGunP) :bNewHidden (!= W 1))
  (Rendering|SetActorHiddenInGame :self (Variables|Default|GetGunR) :bNewHidden (!= W 2))
  (CallFunction|SetStrafe :On (or (or (== W 1) (== W 2)) (not (Variables|Default|GetThirdPerson))))
  (if (or (== W 1) (== W 2))
    (CallFunction|GunAlign)
    (if (== W 1)
      (Animation|Montage|PlaySlotAnimationasDynamicMontage :self %(ai)s :Asset "/Game/Reclaimed/Anims/Weapons/MM_Pistol_Equip_UEFN.MM_Pistol_Equip_UEFN" :SlotNodeName "UpperBody" :BlendInTime 0.2 :BlendOutTime 0.2)
      (else
        (Animation|Montage|PlaySlotAnimationasDynamicMontage :self %(ai)s :Asset "/Game/Reclaimed/Anims/Weapons/MM_Rifle_Equip_UEFN.MM_Rifle_Equip_UEFN" :SlotNodeName "UpperBody" :BlendInTime 0.2 :BlendOutTime 0.2)))
    (Class|WBPHUD|ShowToast :self (Variables|Default|GetHud) :T (Utilities|String|Append (Utilities|String|Append (Utilities|String|Append (select (== W 1) "Pistol  " "Rifle  ") (Utilities|String|ToString(Integer) (select (== W 1) (Variables|Default|GetAmmoP) (Variables|Default|GetAmmoR)))) " | ") (Utilities|String|ToString(Integer) (select (== W 1) (Variables|Default|GetResP) (Variables|Default|GetResR)))) :Secs 2.0)
    (else
      (Animation|Montage|MontageStop :self %(ai)s :InBlendOutTime 0.25))))''' % {'ai': AI}
FN['KnifeView'] = '''(fn KnifeView ()
  (Variables|Default|SetKick (Variables|Default|GetKick)))'''


def run():
    out = {}
    for n, code in FN.items():
        try:
            execute_tool(BT + 'write_graph_dsl', json.dumps({'graph': {'refPath': P + n}, 'code': code}))
            out[n] = 'ok'
        except Exception as e:  # noqa: BLE001
            out[n] = str(e)[:500]
    execute_tool(BT + 'compile_blueprint', json.dumps({'blueprint': BP}))
    return out
