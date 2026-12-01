"""Home screen and Survivors screen, part 2: the widget trees of WBP_Home and WBP_Survivors (empty assets from ue_home_setup.py).
Layout and styling: ue_home_ui.py; logic: bp/home.py. BUILD = False after the first run (the trees exist; adding again duplicates).
Run: python tools/ue/mcpcall.py --script tools/ue/bp/home_widgets.py"""
import json

UMG = 'UMGToolSet.UMGToolSet.'
BUILD = False  # built 2026-11-08
B, T, I, V, H, C, BD, O = ('/Script/UMG.Button', '/Script/UMG.TextBlock', '/Script/UMG.Image', '/Script/UMG.VerticalBox',
                           '/Script/UMG.HorizontalBox', '/Script/UMG.CanvasPanel', '/Script/UMG.Border', '/Script/UMG.Overlay')
HOME = [
    (C, 'Root', None),
    (I, 'ShadeL', 'Root'), (I, 'ShadeR', 'Root'), (I, 'ShadeB', 'Root'), (I, 'ShadeT', 'Root'),
    (T, 'Title', 'Root'), (T, 'TitleSub', 'Root'),
    (H, 'TopBar', 'Root'),
    (BD, 'ChipScrap', 'TopBar'), (T, 'TxtScrap', 'ChipScrap'),
    (BD, 'ChipFuel', 'TopBar'), (T, 'TxtFuel', 'ChipFuel'),
    (BD, 'ChipTime', 'TopBar'), (T, 'TxtTime', 'ChipTime'),
    (V, 'LeftCol', 'Root'),
    (BD, 'CardSurv', 'LeftCol'), (V, 'VSurv', 'CardSurv'), (T, 'TxtSurvTag', 'VSurv'), (T, 'TxtSurvName', 'VSurv'), (T, 'TxtSurvBio', 'VSurv'),
    (BD, 'CardProg', 'LeftCol'), (V, 'VProg', 'CardProg'), (T, 'TxtProgTag', 'VProg'), (T, 'TxtProg1', 'VProg'), (T, 'TxtProg2', 'VProg'),
    (T, 'TxtProg3', 'VProg'),
    (B, 'BtnSurvivors', 'LeftCol'), (T, 'TxtBSurvivors', 'BtnSurvivors'),
    (B, 'BtnSettings', 'LeftCol'), (T, 'TxtBSettings', 'BtnSettings'),
    (B, 'BtnHelp', 'LeftCol'), (T, 'TxtBHelp', 'BtnHelp'),
    (V, 'ModeCol', 'Root'), (T, 'TxtModes', 'ModeCol'),
    (B, 'BtnStory', 'ModeCol'), (V, 'VStory', 'BtnStory'), (T, 'TxtStory', 'VStory'), (T, 'TxtStorySub', 'VStory'),
    (B, 'BtnFree', 'ModeCol'), (V, 'VFree', 'BtnFree'), (T, 'TxtFree', 'VFree'), (T, 'TxtFreeSub', 'VFree'),
    (B, 'BtnHorde', 'ModeCol'), (V, 'VHorde', 'BtnHorde'), (T, 'TxtHorde', 'VHorde'), (T, 'TxtHordeSub', 'VHorde'),
    (B, 'BtnNight', 'ModeCol'), (V, 'VNight', 'BtnNight'), (T, 'TxtNight', 'VNight'), (T, 'TxtNightSub', 'VNight'),
    (B, 'BtnNewStory', 'ModeCol'), (T, 'TxtNewStory', 'BtnNewStory'),
    (B, 'BtnPlay', 'Root'), (V, 'VPlay', 'BtnPlay'), (T, 'TxtPlayBig', 'VPlay'), (T, 'TxtPlayMode', 'VPlay'),
    (B, 'BtnQuit', 'Root'), (T, 'TxtQuit', 'BtnQuit'),
    (T, 'TxtNote', 'Root'),
    (BD, 'HelpPanel', 'Root'), (V, 'VHelp', 'HelpPanel'), (T, 'TxtHelpTitle', 'VHelp'), (T, 'TxtHelpBody', 'VHelp'),
    (B, 'BtnHelpClose', 'VHelp'), (T, 'TxtHelpClose', 'BtnHelpClose'),
    (BD, 'ConfirmPanel', 'Root'), (V, 'VConf', 'ConfirmPanel'), (T, 'TxtConfirm', 'VConf'), (H, 'HConf', 'VConf'),
    (B, 'BtnYes', 'HConf'), (T, 'TxtYes', 'BtnYes'), (B, 'BtnNo', 'HConf'), (T, 'TxtNo', 'BtnNo'),
]
SURV = [
    (C, 'Root', None),
    (I, 'ShadeB', 'Root'), (I, 'ShadeL', 'Root'),
    (T, 'TxtHeader', 'Root'), (T, 'TxtHeaderSub', 'Root'),
    (V, 'Detail', 'Root'), (T, 'TxtName', 'Detail'), (T, 'TxtBio', 'Detail'), (T, 'TxtSelTag', 'Detail'),
    (H, 'Cards', 'Root'),
]
for k in range(6):
    SURV += [(B, 'Card%d' % k, 'Cards'), (O, 'Ov%d' % k, 'Card%d' % k), (I, 'ImgP%d' % k, 'Ov%d' % k), (BD, 'Strip%d' % k, 'Ov%d' % k),
             (T, 'TxtC%d' % k, 'Strip%d' % k), (I, 'Sel%d' % k, 'Ov%d' % k)]
SURV += [(B, 'BtnSelect', 'Root'), (T, 'TxtSelect', 'BtnSelect'), (B, 'BtnBack', 'Root'), (T, 'TxtBack', 'BtnBack')]


def build(asset, spec):
    W = {'refPath': '/Game/Reclaimed/UI/%s.%s' % (asset, asset)}
    P = '/Game/Reclaimed/UI/%s.%s:WidgetTree.' % (asset, asset)
    made = 0
    for cls, name, parent in spec:
        args = {'widgetBlueprint': W, 'widgetClass': {'refPath': cls}, 'widgetDisplayName': name, 'childIndex': -1}
        if parent:
            args['parentWidget'] = {'refPath': P + parent}
        execute_tool(UMG + 'AddWidget', json.dumps(args))
        if parent:
            execute_tool(UMG + 'ToggleWidgetAsVariable', json.dumps({'widgetBlueprint': W, 'widget': {'refPath': P + name}, 'bIsVariable': True}))
        made += 1
    execute_tool(UMG + 'CompileWidgetBlueprint', json.dumps({'widgetBlueprint': W}))
    return made


def run():
    if not BUILD:
        return {'skipped': 'already built'}
    return {'home': build('WBP_Home', HOME), 'survivors': build('WBP_Survivors', SURV)}
