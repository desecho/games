"""IGDB."""

import json
import time
from datetime import date, datetime, timezone
from typing import Optional

import requests
from django.conf import settings
from igdb.wrapper import IGDBWrapper

from ..exceptions import IGDBError
from ..models import Category
from ..types import GameObject
from ..utils import get_cover_url, is_game_released
from .token_cache import IGDBTokenCache
from .types import IGDBGame, IGDBGameRaw

# Full list is available here: https://api-docs.igdb.com/#game-enums
CATEGORY_MAIN_GAME = 0
CATEGORY_DLC = 1
CATEGORY_EXPANSION = 2
CATEGORY_STANDALONE_EXPANSION = 4
CATEGORY_REMAKE = 8
CATEGORY_REMASTER = 9

GAME_CATEGORIES_SUPPORTED = (
    CATEGORY_MAIN_GAME,
    CATEGORY_DLC,
    CATEGORY_EXPANSION,
    CATEGORY_STANDALONE_EXPANSION,
    CATEGORY_REMAKE,
    CATEGORY_REMASTER,
)

GAME_CATEGORIES = {
    CATEGORY_MAIN_GAME: "Main Game",
    CATEGORY_DLC: "DLC",
    CATEGORY_EXPANSION: "Expansion",
    CATEGORY_STANDALONE_EXPANSION: "Standalone Expansion",
    CATEGORY_REMAKE: "Remake",
    CATEGORY_REMASTER: "Remaster",
}

# We have to use a mapping here because CATEGORY_MAIN_GAME is 0 which is not supported by Django as a primary key.
GAME_CATEGORIES_MAPPING = {
    CATEGORY_MAIN_GAME: Category.MAIN_GAME,
    CATEGORY_DLC: Category.DLC,
    CATEGORY_EXPANSION: Category.EXPANSION,
    CATEGORY_STANDALONE_EXPANSION: Category.STANDALONE_EXPANSION,
    CATEGORY_REMAKE: Category.REMAKE,
    CATEGORY_REMASTER: Category.REMASTER,
}

PLATFORM_PC_WINDOWS = 6
PLATFORM_PC_DOS = 13
PLATFORM_STEAMVR = 163
PLATFORM_PS5 = 167
PLATFORM_META_QUEST_3 = 471

PLATFORMS_SUPPORTED = (
    PLATFORM_PC_WINDOWS,
    PLATFORM_PC_DOS,
    PLATFORM_STEAMVR,
    PLATFORM_PS5,
    PLATFORM_META_QUEST_3,
)


class IGDB:
    """IGDB."""

    igdb: IGDBWrapper

    def __init__(self) -> None:
        """Init."""
        token_cache = IGDBTokenCache()
        token = token_cache.get_token()
        self.igdb = IGDBWrapper(settings.IGDB_CLIENT_ID, token)

    @staticmethod
    def _process_release_date(release_date: Optional[int]) -> Optional[date]:
        """Process release date."""
        if release_date is None:
            return None
        return datetime.fromtimestamp(release_date, tz=timezone.utc).date()

    def _process_search_games_results(self, results: list[IGDBGameRaw]) -> list[GameObject]:
        """Process search games results."""
        results_processed: list[GameObject] = []
        for result in results:
            release_date = self._process_release_date(result.get("first_release_date"))
            result_processed: GameObject = {
                "id": result["id"],
                "name": result["name"],
                "category": GAME_CATEGORIES[result["game_type"]],
                "isReleased": is_game_released(release_date),
                "cover": get_cover_url(result["cover"]["image_id"]) if "cover" in result else None,
            }
            results_processed.append(result_processed)
        return results_processed

    def search_games(self, query: str) -> list[GameObject]:
        """Search games."""
        request = f"""
            fields name, cover.image_id, first_release_date, game_type;
            search "{query}";
            where version_parent = null &
                platforms = {PLATFORMS_SUPPORTED} &
                game_type = {GAME_CATEGORIES_SUPPORTED};
            limit {settings.MAX_RESULTS};
        """
        try:
            response = self.igdb.api_request("games", request)
        except Exception as exc:
            raise IGDBError from exc
        results: list[IGDBGameRaw] = json.loads(response)
        return self._process_search_games_results(results)

    def get_games(self, game_ids: list[int]) -> list[GameObject]:
        """Get games by IGDB IDs."""
        if not game_ids:
            return []

        unique_game_ids = list(dict.fromkeys(game_ids))
        game_ids_query = ", ".join(str(game_id) for game_id in unique_game_ids)
        request = f"""
            fields name, cover.image_id, first_release_date, game_type;
            where id = ({game_ids_query}) &
                version_parent = null &
                platforms = {PLATFORMS_SUPPORTED} &
                game_type = {GAME_CATEGORIES_SUPPORTED};
            limit {len(unique_game_ids)};
        """
        try:
            response = self.igdb.api_request("games", request)
        except Exception as exc:
            raise IGDBError from exc
        results: list[IGDBGameRaw] = json.loads(response)
        games = self._process_search_games_results(results)
        games_by_id = {game["id"]: game for game in games}
        return [games_by_id[game_id] for game_id in unique_game_ids if game_id in games_by_id]

    def _process_game(self, game: IGDBGameRaw) -> IGDBGame:
        """Process game."""
        return {
            "id": game["id"],
            "name": game["name"],
            "category_id": GAME_CATEGORIES_MAPPING[game["game_type"]],
            "release_date": self._process_release_date(game.get("first_release_date")),
            "cover": game["cover"]["image_id"] if "cover" in game else None,
        }

    def get_game(self, game_id: int, max_retries: int = 10) -> IGDBGame:
        """Get game."""
        request = f"""
            fields name, cover.image_id, first_release_date, game_type;
            where id = {game_id};
        """
        for attempt in range(max_retries):
            try:
                response = self.igdb.api_request("games", request)
                result: IGDBGameRaw = json.loads(response)[0]
                return self._process_game(result)
            except requests.exceptions.HTTPError as exc:
                if exc.response.status_code == 429:
                    wait_time = 2**attempt  # Exponential backoff
                    print(f"Rate limit hit. Retrying in {wait_time} seconds...")
                    time.sleep(wait_time)
                    continue
                raise IGDBError from exc
        raise IGDBError("Too many requests to IGDB API")
