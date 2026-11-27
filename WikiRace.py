"""WikiRock: Wikipedia link race for one or two players."""

import json
import random
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

API_URL = "https://en.wikipedia.org/w/api.php"
USER_AGENT = "WikiRockStudentGame/1.0 (educational Wikipedia link race)"
MAX_CHOICES = 10
MAX_CLICKS = 15
BANDS = [
    "Linkin Park",
    "Fall Out Boy",
    "My Chemical Romance",
    "Green Day",
    "Muse (band)",
    "Blink-182",
    "Paramore",
    "Sum 41",
    "Avril Lavigne",
    "Foo Fighters",
    "Panic! at the Disco",
    "The Killers",
]
MUSIC_WORDS = (
    "rock", "punk", "band", "music", "album", "song", "guitar",
    "metal", "emo", "alternative", "pop", "singer", "artist",
    "concert", "drum", "vocal", "record", "festival", "tour",
)
LINK_CACHE = {}


def wikipedia_links(title):
    """Return actual Wikipedia article links, following API continuation."""
    if title in LINK_CACHE:
        return LINK_CACHE[title]

    all_links = []
    continuation = {}
    canonical_title = title
    while True:
        params = {
            "action": "query",
            "prop": "links",
            "titles": title,
            "plnamespace": 0,
            "pllimit": "max",
            "redirects": 1,
            "format": "json",
            "formatversion": 2,
        }
        params.update(continuation)
        url = API_URL + "?" + urlencode(params)
        request = Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urlopen(request, timeout=12) as response:
                data = json.load(response)
        except (URLError, HTTPError, TimeoutError, ValueError) as error:
            raise RuntimeError("Wikipedia request failed: {}".format(error)) from error

        pages = data.get("query", {}).get("pages", [])
        if not pages or pages[0].get("missing"):
            raise RuntimeError("Wikipedia article not found: {}".format(title))
        page = pages[0]
        canonical_title = page["title"]
        all_links.extend(link["title"] for link in page.get("links", []))
        continuation = data.get("continue", {})
        if not continuation:
            break

    result = (canonical_title, sorted(set(all_links), key=str.casefold))
    LINK_CACHE[title] = result
    LINK_CACHE[canonical_title] = result
    return result


def visible_links(title):
    """Show a consistent, limited set of real, music-related outgoing links."""
    canonical, links = wikipedia_links(title)
    band_names = {band.casefold() for band in BANDS}
    relevant_bands = [
        link for link in links if link.casefold() in band_names
    ]
    relevant_music = [
        link for link in links
        if link not in relevant_bands
        and any(word in link.casefold() for word in MUSIC_WORDS)
    ]
    if len(relevant_bands) >= MAX_CHOICES:
        choices = relevant_bands[:MAX_CHOICES]
    else:
        choices = (relevant_bands + relevant_music)[:MAX_CHOICES]
    if not choices:
        choices = links[:MAX_CHOICES]
    return canonical, choices


def find_route():
    """Find a verified route of 2 or 3 clicks within displayed choices.

    The destination is not directly linked from the starting article.
    Only routes through displayed lists are accepted.
    """
    starts = random.sample(BANDS, len(BANDS))
    targets = {name.casefold(): name for name in BANDS}
    for start in starts:
        try:
            start_title, first_choices = visible_links(start)
            _, all_start_links = wikipedia_links(start_title)
        except RuntimeError:
            continue
        direct = {name.casefold() for name in all_start_links}
        visited = {start_title.casefold()}
        frontier = [(title, [start_title, title]) for title in first_choices]
        for depth in (2, 3):
            next_frontier = []
            random.shuffle(frontier)
            for current, path in frontier[:16]:
                if current.casefold() in visited:
                    continue
                visited.add(current.casefold())
                try:
                    _, choices = visible_links(current)
                except RuntimeError:
                    continue
                candidates = [
                    link for link in choices
                    if link.casefold() in targets
                    and link.casefold() not in direct
                    and link.casefold() != start_title.casefold()
                ]
                if candidates:
                    target = random.choice(candidates)
                    return start_title, target, path + [target]
                if depth == 2:
                    next_frontier.extend(
                        (link, path + [link]) for link in choices
                        if link.casefold() not in visited
                    )
            frontier = next_frontier
    return None


def choose_number(prompt, minimum, maximum):
    while True:
        answer = input(prompt).strip()
        if answer.isdigit() and minimum <= int(answer) <= maximum:
            return int(answer)
        print("Please enter a number from {} to {}.".format(minimum, maximum))


def play_turn(player, round_number, start, target):
    current = start
    path = [start]
    print("\nROUND {} - PLAYER {}".format(round_number, player))
    print("Start: {} | Destination: {}".format(start, target))
    input("Press Enter to start...")
    for clicks in range(MAX_CLICKS):
        try:
            current, choices = visible_links(current)
        except RuntimeError as error:
            print(error)
            print("This turn could not be completed.")
            return None
        print("\nCurrent: {} | Target: {} | Clicks: {}".format(
            current, target, clicks
        ))
        if current.casefold() == target.casefold():
            print("TARGET REACHED in {} clicks!".format(clicks))
            print("Route: " + " -> ".join(path))
            return clicks
        if not choices:
            print("No links available. Turn not completed.")
            return None
        for number, title in enumerate(choices, 1):
            print("{}. {}".format(number, title))
        print("B. Go back one page (costs a click) | Q. End turn")
        while True:
            answer = input("Choice: ").strip().lower()
            if answer == "q":
                return None
            if answer == "b":
                if len(path) > 1:
                    path.pop()
                    current = path[-1]
                    break
                print("You are already at the start.")
            elif answer.isdigit() and 1 <= int(answer) <= len(choices):
                current = choices[int(answer) - 1]
                path.append(current)
                break
            else:
                print("Choose a displayed number, B, or Q.")
    if current.casefold() == target.casefold():
        print("TARGET REACHED in {} clicks!".format(MAX_CLICKS))
        return MAX_CLICKS
    print("Maximum clicks reached. Turn not completed.")
    return None


def scoreboard(scores):
    print("\nSCOREBOARD")
    for player, results in enumerate(scores, 1):
        if any(score is None for score in results):
            print("Player {}: incomplete ({} completed)".format(
                player, sum(score is not None for score in results)
            ))
        else:
            print("Player {}: {} clicks".format(player, sum(results)))


def play_game(players, rounds):
    while True:
        scores = [[] for _ in range(players)]
        print("\nPreparing real Wikipedia routes...")
        for round_number in range(1, rounds + 1):
            route = find_route()
            if route is None:
                print("Could not verify a playable route with the 10-link limit.")
                print("Check Wikipedia access, then choose Return to Menu or Quit.")
                break
            start, target, _ = route
            for player in range(1, players + 1):
                scores[player - 1].append(
                    play_turn(player, round_number, start, target)
                )
            scoreboard(scores)
        else:
            print("\nFINAL RESULTS")
            scoreboard(scores)
            if players == 2:
                eligible = [
                    (sum(results), number)
                    for number, results in enumerate(scores, 1)
                    if len(results) == rounds and all(x is not None for x in results)
                ]
                if eligible:
                    best = min(total for total, _ in eligible)
                    winners = [number for total, number in eligible if total == best]
                    if len(winners) == 1:
                        print("Winner: Player {} ({} clicks)!".format(
                            winners[0], best
                        ))
                    else:
                        print("Tie at {} clicks!".format(best))
                else:
                    print("No winner: no player finished every round.")
        print("\n1. Play Again | 2. Return to Main Menu | 3. Quit")
        choice = choose_number("Choice: ", 1, 3)
        if choice == 1:
            continue
        return choice == 3


def main():
    print("WIKIROCK - WIKIPEDIA LINK RACE")
    print("Follow real article links. Fewest clicks wins.")
    while True:
        print("\nMAIN MENU")
        print("1. Start Game | 2. Quit")
        if choose_number("Choice: ", 1, 2) == 2:
            break
        players = choose_number("Number of players (1-2): ", 1, 2)
        rounds = choose_number("Number of rounds (1-5): ", 1, 5)
        if play_game(players, rounds):
            break
    print("Thanks for playing WikiRock!")


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        print("\nGame closed.")
