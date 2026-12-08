from django.contrib.staticfiles.storage import ManifestStaticFilesStorage
from whitenoise.storage import CompressedManifestStaticFilesStorage


class StaticStorage(CompressedManifestStaticFilesStorage):
    """whitenoise's compressed, hashed static files, without rewriting source-map comments.

    The vendored Bootstrap and Chart.js builds end with `sourceMappingURL=…map`, but the maps aren't
    vendored (browsers only fetch them with dev tools open), so hashing those references fails
    collectstatic. CSS `url()`/`@import` references are still hashed.
    """

    patterns = tuple(
        (glob, tuple(p for p in rules if "sourceMappingURL" not in str(p)))
        for glob, rules in ManifestStaticFilesStorage.patterns
    )
