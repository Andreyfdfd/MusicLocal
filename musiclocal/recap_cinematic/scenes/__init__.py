from dataclasses import dataclass


@dataclass(frozen=True)
class SceneSpec:
    id: str
    title: str
    composition: str


SCENES = (
    SceneSpec(
        "opening",
        "Твой музыкальный год",
        "original_logo"
    ),
    SceneSpec(
        "time",
        "Время с музыкой",
        "time_orbit"
    ),
    SceneSpec(
        "universe",
        "Твоя музыкальная вселенная",
        "three_metrics"
    ),
    SceneSpec(
        "track",
        "Композиция года",
        "vinyl_feature"
    ),
    SceneSpec(
        "tracks",
        "Топ-5 композиций",
        "cover_gallery"
    ),
    SceneSpec(
        "artist",
        "Исполнитель года",
        "artist_feature"
    ),
    SceneSpec(
        "artists",
        "Топ-5 исполнителей",
        "artist_orbits"
    ),
    SceneSpec(
        "album",
        "Альбом года",
        "album_gallery"
    ),
    SceneSpec(
        "genres",
        "Твой музыкальный спектр",
        "wave_spectrum"
    ),
    SceneSpec(
        "activity",
        "Ритм твоего года",
        "clean_activity_curve"
    ),
    SceneSpec(
        "discoveries",
        "Новые горизонты",
        "discovery_feature"
    ),
    SceneSpec(
        "portrait",
        "Твой музыкальный портрет",
        "personal_cat"
    ),
    SceneSpec(
        "closing",
        "До встречи на Луне",
        "closing_cat"
    ),
)

SCENE_BY_ID = {
    scene.id: scene for scene in SCENES
}
