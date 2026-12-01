"""Render one level sequence with Movie Render Queue in the running editor (PIE executor: the game runs while it renders).
usage: python tools/ue/uerun.py tools/ue/cine/mrq_render.py <sequence path> <out dir> <width> <height> [spatial] [temporal] [warmup] [jpg|png|exr]
Writes frames <out dir>/<seq>.<frame>.jpg plus <seq>.wav (game audio; the editor must run with -deterministicaudio).
Returns at once; the render finishes in the background (poll for the .wav, which is written last)."""
import sys
import unreal

seq_path, out_dir = sys.argv[1], sys.argv[2]
w, h = int(sys.argv[3]), int(sys.argv[4])
spatial = int(sys.argv[5]) if len(sys.argv) > 5 else 1
temporal = int(sys.argv[6]) if len(sys.argv) > 6 else 1
warm = int(sys.argv[7]) if len(sys.argv) > 7 else 32
fmt = sys.argv[8] if len(sys.argv) > 8 else "jpg"

qs = unreal.get_editor_subsystem(unreal.MoviePipelineQueueSubsystem)
q = qs.get_queue()
for j in list(q.get_jobs()):
    q.delete_job(j)
job = q.allocate_new_job(unreal.MoviePipelineExecutorJob)
job.sequence = unreal.SoftObjectPath(seq_path)
job.map = unreal.SoftObjectPath("/Game/Reclaimed/Maps/City.City")
job.job_name = seq_path.split(".")[-1]
cfg = job.get_configuration()
outs = cfg.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting)
outs.output_directory = unreal.DirectoryPath(out_dir)
outs.output_resolution = unreal.IntPoint(w, h)
outs.file_name_format = "{sequence_name}.{frame_number}"
outs.zero_pad_frame_numbers = 5
outs.use_custom_frame_rate = False
cfg.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
cls = {"jpg": unreal.MoviePipelineImageSequenceOutput_JPG, "png": unreal.MoviePipelineImageSequenceOutput_PNG,
       "exr": unreal.MoviePipelineImageSequenceOutput_EXR}[fmt]
cfg.find_or_add_setting_by_class(cls)
cfg.find_or_add_setting_by_class(unreal.MoviePipelineWaveOutput)
if "--noui" not in sys.argv:
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineWidgetRenderer)
aa = cfg.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting)
aa.spatial_sample_count = spatial
aa.temporal_sample_count = temporal
aa.override_anti_aliasing = False
# engine warm-up ticks the game without rendering (bp/demo.py DemoHold covers it: she starts moving as recording begins);
# a few rendered warm-up frames settle Lumen and the temporal history
aa.engine_warm_up_count = warm
aa.render_warm_up_count = 12
aa.render_warm_up_frames = True
gs = cfg.find_or_add_setting_by_class(unreal.MoviePipelineGameOverrideSetting)
# Epic, not Cinematic, scalability, and normal texture streaming: Cinematic + fully loaded textures hung the GPU (DXGI_ERROR_DEVICE_HUNG)
gs.cinematic_quality_settings = False
gs.texture_streaming = unreal.MoviePipelineTextureStreamingMethod.NONE
gs.use_lod_zero = False
gs.disable_hlods = False
# SoftGameModeOverride (the old GameModeOverride is ignored): the project's own game mode, so the real player, controller and
# camera play, without MRQ's cinematic mode (which blocks movement and look input and swaps in a DefaultPawn)
gs.set_editor_property("soft_game_mode_override", unreal.EditorAssetLibrary.load_blueprint_class("/Game/Blueprints/GM_Sandbox"))
cv = cfg.find_or_add_setting_by_class(unreal.MoviePipelineConsoleVariableSetting)
for k, v in (("r.MotionBlurQuality", 4), ("r.MotionBlur.Amount", 0.12), ("r.MotionBlur.Max", 1.5), ("r.Tonemapper.Sharpen", 0.6), ("r.Lumen.Reflections.Allow", 1), ("t.MaxFPS", 0)):
    try:
        cv.add_or_update_console_variable(k, v)
    except Exception:
        pass
ex = unreal.MoviePipelinePIEExecutor()
qs.render_queue_with_executor_instance(ex)
print("render started", seq_path, out_dir, w, h, spatial, temporal, fmt)
