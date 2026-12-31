"""Interface Pygame — liste ROMs et lancement MAME (mode tate / 2 joueurs)."""
from __future__ import annotations

import os
import subprocess
import sys
import time
from dataclasses import dataclass
from typing import Any, Iterator, List, Optional

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame  # noqa: E402

from . import __version__  # noqa: E402
from .config_io import (  # noqa: E402
    load_variables_namespace,
    options_signal_path,
    read_placement_from_ini,
)
from .mame_launch import (  # noqa: E402
    find_metadata,
    game_display_info,
    launch_mame,
    load_rom_metadata,
)
from .paths import PROJECT_ROOT, chdir_project, resolve_path  # noqa: E402
from .proc_util import iter_process_cmdlines, terminate_pid  # noqa: E402

_MAMEWINDOW_MODULE = "big_screen.mamewindow"
_OPTIONS_MODULE = "big_screen.options"
BLANC = (255, 255, 255)
NOIR = (0, 0, 0)
GRIS = (100, 100, 100)


@dataclass(frozen=True)
class Element:
    nom: str  # nom affiché
    fichier: str  # nom réel du fichier/dossier
    est_dossier: bool


def _subprocess_kwargs_no_console() -> dict:
    kw: dict = {"cwd": PROJECT_ROOT}
    if sys.platform == "win32" and hasattr(subprocess, "CREATE_NO_WINDOW"):
        kw["creationflags"] = subprocess.CREATE_NO_WINDOW
    return kw


def _cmdline_has_mamewindow_daemon(cmdline: list[str] | None) -> bool:
    if not cmdline:
        return False
    for part in cmdline:
        s = part or ""
        if s == "--mamewindow" or _MAMEWINDOW_MODULE in s:
            return True
    return False


def _iter_mamewindow_daemon_pids() -> Iterator[int]:
    for pid, cl in iter_process_cmdlines():
        if _cmdline_has_mamewindow_daemon(cl):
            yield pid


def _mamewindow_deja_actif() -> bool:
    return any(True for _ in _iter_mamewindow_daemon_pids())


def _terminer_mamewindow() -> None:
    for pid in list(_iter_mamewindow_daemon_pids()):
        terminate_pid(pid)


def _try_import_cv2() -> Any:
    try:
        import cv2  # type: ignore[import-untyped]

        return cv2
    except ImportError:
        return None


def _video_capture(cv2: Any, path: str) -> Any:
    cap = cv2.VideoCapture(path)
    if cap.isOpened():
        try:
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        except Exception:  # noqa: BLE001
            pass
    return cap


def _bgr_frame_to_surface(cv2: Any, frame: Any, width: int, height: int) -> pygame.Surface:
    resized = cv2.resize(frame, (width, height))
    rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
    return pygame.image.frombuffer(rgb.tobytes(), (width, height), "RGB")


def _couleur_fond_tuple(v: Any) -> tuple[int, int, int]:
    """Accepte un tuple RVB ou une chaîne '#rrggbb' (ex. '#ffd600')."""
    if isinstance(v, str) and v.startswith("#") and len(v) >= 7:
        h = v.strip().lstrip("#")
        try:
            return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        except ValueError:
            return 255, 214, 0
    if isinstance(v, (tuple, list)) and len(v) >= 3:
        return int(v[0]), int(v[1]), int(v[2])
    return 255, 214, 0


def _try_set_window_icon() -> None:
    """Icône fenêtre : icon.png si présent, sinon aperçu depuis header.png."""
    for filename, scale32 in (("icon.png", False), ("header.png", True)):
        path = os.path.join(PROJECT_ROOT, "assets", filename)
        if not os.path.isfile(path):
            continue
        try:
            surf = pygame.image.load(path)
            if scale32 and surf.get_size() != (32, 32):
                surf = pygame.transform.smoothscale(surf, (32, 32))
            pygame.display.set_icon(surf)
            return
        except pygame.error:
            continue


class BigScreenApp:
    TITRE_FENETRE = "Big Screen"

    def __init__(self) -> None:
        chdir_project()
        self.X, self.Y, self.LARGEUR_FENETRE, self.HAUTEUR_FENETRE, self.sans_contours = (
            read_placement_from_ini()
        )
        if sys.platform != "win32":
            os.environ["SDL_VIDEO_WINDOW_POS"] = f"{self.X},{self.Y}"
        pygame.init()
        self.cfg: dict[str, Any] = load_variables_namespace()
        self._bind_cfg()

        self.fenetre: pygame.Surface
        self._init_window_and_style()
        self._init_background()

        self._reload_header(self.LARGEUR_FENETRE)
        self._reload_footer(self.LARGEUR_FENETRE)

        self.jeux_dict = self._load_game_lists(self.cfg["CHEMIN_LISTE_JEUX"])
        self.metadata = load_rom_metadata(self.cfg.get("CHEMIN_METADONNEES_JEUX", "config/roms_tate.json"))

        self.police = pygame.font.Font(None, int(self.cfg["TAILLE_POLICE"]))
        self.police_details = pygame.font.Font(None, 18)
        self.ligne_hauteur = int(self.cfg["HAUTEUR_LIGNE"])
        self.max_lignes = int(self.cfg["MAX_LIGNES"])
        self.element_selectionne = 0
        self.element_selectionne_float = 0.0
        self.vitesse_defilement = max(1, int(self.cfg["VITESSE_DEFILEMENT"]))
        self.temps_defilement = 0.0
        self.direction_defilement = 0
        self.direction_defilement_horizontal = 0

        self._message: str | None = None
        self._message_fin = 0.0
        self.chemin_actuel = resolve_path(self.cfg["CHEMIN_INITIAL"])
        self.historique_chemins: List[str] = []
        if not os.path.isdir(self.chemin_actuel):
            try:
                os.makedirs(self.chemin_actuel, exist_ok=True)
                self._set_message("Dossier roms créé : placez-y vos ROMs")
            except OSError:
                self._set_message("Dossier de ROMs introuvable")
        self.elements: List[Element] = self._explorer_repertoire(self.chemin_actuel)

        self._build_menu_surfaces()
        self._build_about_surface()

        self._highlight_cache: tuple[int, int] | None = None
        self._highlight_surf: pygame.Surface | None = None

        # Le suivi de fenêtre MAME n'a de sens que sous Windows.
        self._mamewindow_proc: subprocess.Popen | None = None
        if sys.platform == "win32" and not _mamewindow_deja_actif():
            cmd = (
                [sys.executable, "--mamewindow"]
                if getattr(sys, "frozen", False)
                else [sys.executable, "-m", _MAMEWINDOW_MODULE]
            )
            self._mamewindow_proc = subprocess.Popen(cmd, **_subprocess_kwargs_no_console())

        self._options_poll_next = 0.0

    # ------------------------------------------------------------------ config
    def _bind_cfg(self) -> None:
        c = self.cfg
        self.fps = max(1, int(c["FPS"]))
        self.vitesse_h = float(c["VITESSE_DEFILEMENT_HORIZONTAL"])
        self.touches = {
            "haut": c["TOUCHE_HAUT"],
            "bas": c["TOUCHE_BAS"],
            "gauche": c["TOUCHE_GAUCHE"],
            "droite": c["TOUCHE_DROITE"],
            "entree": c["TOUCHE_ENTREE"],
            "retour": c["TOUCHE_RETOUR"],
        }
        self.chemin_video_attract = str(c["CHEMIN_VIDEO_ATTRACT"])
        self.mode_tate = bool(c.get("MODE_TATE", True))
        self.afficher_details = bool(c.get("AFFICHER_DETAILS_JEU", True))

    def _load_game_lists(self, path: str) -> dict[str, str]:
        jeux: dict[str, str] = {}
        full = resolve_path(path)
        if not os.path.isfile(full):
            print(f"Liste des jeux introuvable : {full}")
            return jeux
        try:
            with open(full, "r", encoding="utf-8-sig") as fichier:
                for ligne in fichier:
                    ligne = ligne.strip()
                    if not ligne or ";" not in ligne:
                        continue
                    archive, nom = ligne.split(";", 1)
                    archive, nom = archive.strip(), nom.strip()
                    if archive:
                        jeux[archive] = nom or archive
        except OSError as e:
            print(f"Erreur lecture liste des jeux : {e}")
        return jeux

    # ------------------------------------------------------------------ window
    def _init_window_and_style(self) -> None:
        _try_set_window_icon()
        flags = pygame.NOFRAME if self.sans_contours else 0
        self.fenetre = pygame.display.set_mode(
            (self.LARGEUR_FENETRE, self.HAUTEUR_FENETRE), flags
        )
        pygame.display.set_caption(self.TITRE_FENETRE)
        self._apply_win32_frame()

    def _apply_win32_frame(self) -> None:
        if sys.platform != "win32":
            return
        import win32con
        import win32gui

        try:
            hwnd = pygame.display.get_wm_info().get("window")
        except (pygame.error, KeyError, AttributeError):
            hwnd = None
        if not hwnd:
            # Pilote vidéo sans fenêtre native (ex. SDL_VIDEODRIVER=dummy) : rien à styler.
            return
        style = win32gui.GetWindowLong(hwnd, win32con.GWL_STYLE)
        bits = (
            win32con.WS_CAPTION
            | win32con.WS_THICKFRAME
            | win32con.WS_MINIMIZEBOX
            | win32con.WS_MAXIMIZEBOX
            | win32con.WS_SYSMENU
        )
        if self.sans_contours:
            style &= ~bits
        else:
            style |= bits
        win32gui.SetWindowLong(hwnd, win32con.GWL_STYLE, style)
        win32gui.SetWindowPos(
            hwnd,
            win32con.HWND_TOP,
            self.X,
            self.Y,
            self.LARGEUR_FENETRE,
            self.HAUTEUR_FENETRE,
            win32con.SWP_FRAMECHANGED | win32con.SWP_SHOWWINDOW,
        )

    def _init_background(self) -> None:
        cv2 = _try_import_cv2()
        self._opencv = cv2
        want_video = bool(self.cfg["UTILISER_VIDEO"])
        if want_video and cv2 is None:
            print(
                "UTILISER_VIDEO=True sans OpenCV : fond en image. "
                "pip install opencv-python-headless ou voir requirements-video.txt pour les .mp4."
            )
        self.utiliser_video = want_video and cv2 is not None
        self.video: Any = None
        if self.utiliser_video and cv2 is not None:
            self.video = _video_capture(cv2, resolve_path(self.cfg["CHEMIN_VIDEO"]))
            ok = False
            if self.video is not None and self.video.isOpened():
                ok, _ = self.video.read()
            if ok:
                self.video.set(cv2.CAP_PROP_POS_FRAMES, 0)
            else:
                print("Erreur lors du chargement de la vidéo")
                if self.video is not None:
                    self.video.release()
                self.video = None
                self.utiliser_video = False
        self.fond: Optional[pygame.Surface] = None
        self.fond_couleur: tuple[int, int, int] | None = None
        if not self.utiliser_video:
            if bool(self.cfg.get("UTILISER_COULEUR_FOND", False)):
                self.fond_couleur = _couleur_fond_tuple(self.cfg.get("COULEUR_FOND", "#ffd600"))
            else:
                try:
                    img = pygame.image.load(resolve_path(self.cfg["CHEMIN_IMAGE_FOND"]))
                    self.fond = pygame.transform.scale(
                        img, (self.LARGEUR_FENETRE, self.HAUTEUR_FENETRE)
                    )
                except (pygame.error, FileNotFoundError, OSError):
                    self.fond_couleur = NOIR

    def refresh_placement(self) -> None:
        self.X, self.Y, self.LARGEUR_FENETRE, self.HAUTEUR_FENETRE, self.sans_contours = (
            read_placement_from_ini()
        )
        lw, lh = self.LARGEUR_FENETRE, self.HAUTEUR_FENETRE
        if sys.platform != "win32":
            os.environ["SDL_VIDEO_WINDOW_POS"] = f"{self.X},{self.Y}"
        _try_set_window_icon()
        flags = pygame.NOFRAME if self.sans_contours else 0
        self.fenetre = pygame.display.set_mode((lw, lh), flags)
        self._apply_win32_frame()
        pygame.time.wait(50)

        self._reload_header(lw)
        if self.utiliser_video and self._opencv is not None:
            if self.video is not None:
                self.video.release()
            self.video = _video_capture(self._opencv, resolve_path(self.cfg["CHEMIN_VIDEO"]))
        elif self.fond is not None:
            try:
                img = pygame.image.load(resolve_path(self.cfg["CHEMIN_IMAGE_FOND"]))
                self.fond = pygame.transform.scale(img, (lw, lh))
            except (pygame.error, FileNotFoundError, OSError):
                self.fond = None
                self.fond_couleur = NOIR
        self._reload_footer(lw)
        self._build_about_surface()
        self._highlight_cache = None

    def _reload_header(self, window_width: int) -> None:
        """Bandeau : marge réglable (MARGE_HEADER / MARGE_HEADER_HAUT), ratio conservé."""
        mx = max(0, int(self.cfg.get("MARGE_HEADER", 0)))
        mh = max(0, int(self.cfg.get("MARGE_HEADER_HAUT", 0)))
        inner_w = window_width - 2 * mx
        if inner_w < 1:
            mx = max(0, (window_width - 1) // 2)
            inner_w = max(1, window_width - 2 * mx)
        self.marge_header_x = mx
        self.marge_header_haut = mh
        try:
            img = pygame.image.load(resolve_path(self.cfg["CHEMIN_IMAGE_HEADER"]))
            iw, ih = img.get_size()
            iw = max(iw, 1)
            hh = max(1, int(round(ih * inner_w / iw)))
            self.header = pygame.transform.smoothscale(img, (inner_w, hh))
            self.taille_header_y = hh
        except (pygame.error, FileNotFoundError, OSError):
            self.header = pygame.Surface((inner_w, 1), pygame.SRCALPHA)
            self.taille_header_y = 0
        self.offset_liste_y = mh + self.taille_header_y

    def _reload_footer(self, window_width: int) -> None:
        """Pied de page (ratio conservé) ; sinon bandeau noir pour la ligne de détails."""
        path = resolve_path(self.cfg.get("CHEMIN_IMAGE_FOOTER", "assets/footer.png"))
        self.footer: Optional[pygame.Surface] = None
        if os.path.isfile(path):
            try:
                img = pygame.image.load(path)
                iw, ih = img.get_size()
                iw = max(iw, 1)
                fh = max(1, int(round(ih * window_width / iw)))
                self.footer = pygame.transform.smoothscale(img, (window_width, fh))
                self.taille_footer_y = fh
                return
            except (pygame.error, OSError):
                pass
        self.taille_footer_y = 26 if self.afficher_details else 0

    def _max_lignes_visibles(self, lw: int, lh: int) -> int:
        th = getattr(self, "offset_liste_y", self.taille_header_y)
        tf = getattr(self, "taille_footer_y", 0)
        dispo = lh - th - tf
        if dispo <= 0 or self.ligne_hauteur <= 0:
            return 0
        nlines = dispo // self.ligne_hauteur
        return max(0, min(self.max_lignes, int(nlines)))

    # ---------------------------------------------------------------- elements
    def _explorer_repertoire(self, chemin: str) -> list[Element]:
        elements: list[Element] = []
        if not os.path.isdir(chemin):
            return elements
        try:
            noms = os.listdir(chemin)
        except OSError as e:
            print(f"Impossible de lire {chemin} : {e}")
            return elements
        dossiers = sorted(
            (
                n
                for n in noms
                if not n.startswith(".") and os.path.isdir(os.path.join(chemin, n))
            ),
            key=str.casefold,
        )
        fichiers = sorted(
            (
                n
                for n in noms
                if not n.startswith(".")
                and os.path.isfile(os.path.join(chemin, n))
                and n.lower().endswith((".zip", ".7z"))
            ),
            key=str.casefold,
        )
        for d in dossiers:
            elements.append(Element(d, d, True))
        for f in fichiers:
            elements.append(Element(self.jeux_dict.get(f, f), f, False))
        return elements

    def lancer_jeu(self, fichier: str, chemin_actuel: str) -> Optional[list[str]]:
        chemin_complet = os.path.join(chemin_actuel, fichier)
        if not os.path.isfile(chemin_complet):
            self._set_message(f"ROM introuvable : {fichier}")
            print(f"Erreur : Le fichier {chemin_complet} n'existe pas")
            return None
        try:
            cmd = launch_mame(chemin_complet, self.cfg, self.metadata, project_root=PROJECT_ROOT)
        except FileNotFoundError:
            self._set_message("MAME introuvable (MAME_EXECUTABLE)")
            print("Erreur : MAME est introuvable. Vérifiez MAME_EXECUTABLE dans config/variables.ini")
            return None
        except Exception as e:  # noqa: BLE001
            self._set_message(f"Erreur lancement : {e}")
            print(f"Erreur lancement MAME : {e}")
            return None
        print(f"Lancement du jeu : {' '.join(cmd)}")
        return cmd

    # ------------------------------------------------------------------ UI bits
    def _set_message(self, texte: str, duree: float = 4.0) -> None:
        self._message = texte
        self._message_fin = time.monotonic() + duree

    def _build_menu_surfaces(self) -> None:
        self.menu_contextuel = pygame.Surface((150, 120))
        self.menu_contextuel.fill(GRIS)
        self.texte_fermer = self.police.render("Fermer", True, BLANC)
        self.texte_attract = self.police.render("Mode attract", True, BLANC)
        self.texte_options = self.police.render("Options", True, BLANC)
        self.texte_apropos = self.police.render("A propos", True, BLANC)

    def _build_about_surface(self) -> None:
        w, h = self.LARGEUR_FENETRE, self.HAUTEUR_FENETRE
        self.info_apropos = pygame.Surface((w, h))
        self.info_apropos.fill(NOIR)
        self.info_apropos.set_alpha(200)
        lignes = (
            "Programme créé par Mik",
            "Sous licence GPL 3.0",
            f"Version {__version__}",
        )
        for i, texte in enumerate(lignes):
            surf = self.police.render(texte, True, BLANC)
            y = h // 2 + (i - 1) * 50
            self.info_apropos.blit(surf, (w // 2 - surf.get_width() // 2, y))

    def _get_highlight_surface(self) -> pygame.Surface:
        key = (self.LARGEUR_FENETRE, self.ligne_hauteur)
        if self._highlight_cache != key or self._highlight_surf is None:
            s = pygame.Surface((key[0], key[1]))
            s.set_alpha(128)
            s.fill(GRIS)
            self._highlight_cache = key
            self._highlight_surf = s
        return self._highlight_surf

    def _render_tronque(
        self, texte: str, couleur: tuple[int, int, int], largeur_max: int, font: pygame.font.Font | None = None
    ) -> pygame.Surface:
        font = font or self.police
        surf = font.render(texte, True, couleur)
        if surf.get_width() <= largeur_max:
            return surf
        t = texte
        while t and surf.get_width() > largeur_max:
            t = t[:-1]
            surf = font.render(t + "...", True, couleur)
        return surf

    def _details_texte(self, el: Element | None) -> str:
        if el is None or el.est_dossier:
            return ""
        parties = [el.fichier]
        meta = find_metadata(self.metadata, el.fichier)
        if meta:
            try:
                joueurs = int(meta.get("joueurs") or 0)
            except (TypeError, ValueError):
                joueurs = 0
            if joueurs > 0:
                jtxt = f"{joueurs}J"
                if meta.get("simultane") is True:
                    jtxt += " simultane"
                parties.append(jtxt)
            info = game_display_info(meta)
            if info:
                vertical, dw, dh = info
                if vertical:
                    parties.append(f"tate {dw}x{dh}")
                elif str(self.cfg.get("ROTATION_HORIZONTAUX", "ror")).lower() in ("ror", "rol"):
                    parties.append(f"{dw}x{dh} pivote")
                else:
                    parties.append(f"{dw}x{dh}")
        return " | ".join(parties)

    # ------------------------------------------------------------------ options
    def _poll_options_signal(self, now: float) -> None:
        if now < self._options_poll_next:
            return
        self._options_poll_next = now + 0.2
        path = options_signal_path()
        if not os.path.isfile(path):
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read().strip()
            if content == "1":
                self.refresh_placement()
                with open(path, "w", encoding="utf-8") as f:
                    f.write("0")
        except OSError:
            pass

    def _spawn_options(self) -> None:
        if getattr(sys, "frozen", False):
            cmd = [sys.executable, "--options"]
        else:
            cmd = [sys.executable, "-m", _OPTIONS_MODULE]
        subprocess.Popen(cmd, cwd=PROJECT_ROOT)

    def _charger_attract(self) -> tuple[Any, Optional[pygame.Surface]]:
        video_attract = None
        attract_image: Optional[pygame.Surface] = None
        lw, lh = self.LARGEUR_FENETRE, self.HAUTEUR_FENETRE
        if self._opencv is not None:
            video_attract = _video_capture(
                self._opencv, resolve_path(self.chemin_video_attract)
            )
            ok = False
            if video_attract is not None and video_attract.isOpened():
                ok, _ = video_attract.read()
            if ok:
                video_attract.set(self._opencv.CAP_PROP_POS_FRAMES, 0)
            else:
                if video_attract is not None:
                    video_attract.release()
                video_attract = None
        if video_attract is None:
            img_path = resolve_path(
                self.cfg.get("CHEMIN_IMAGE_ATTRACT", self.cfg.get("CHEMIN_IMAGE_FOND", "assets/bg.jpg"))
            )
            try:
                attract_image = pygame.transform.scale(pygame.image.load(img_path), (lw, lh))
            except (pygame.error, FileNotFoundError, OSError):
                attract_image = pygame.Surface((lw, lh))
                attract_image.fill(self.fond_couleur or NOIR)
        return video_attract, attract_image

    # --------------------------------------------------------------------- run
    def run(self, max_frames: int | None = None, screenshot_path: str | None = None) -> None:
        en_cours = True
        horloge = pygame.time.Clock()
        afficher_menu = False
        position_menu = (0, 0)
        attract_mode = False
        video_attract: Any = None
        attract_image: Optional[pygame.Surface] = None
        afficher_apropos = False
        t = self.touches
        frames = 0

        while en_cours:
            temps_ecoule = horloge.tick(self.fps)
            now = time.monotonic()
            self._poll_options_signal(now)

            lw, lh = self.LARGEUR_FENETRE, self.HAUTEUR_FENETRE
            menu_w, menu_h = self.menu_contextuel.get_size()

            for evenement in pygame.event.get():
                if evenement.type == pygame.QUIT:
                    en_cours = False
                elif evenement.type == pygame.MOUSEBUTTONDOWN:
                    if afficher_apropos:
                        afficher_apropos = False
                    elif evenement.button == 3:
                        afficher_menu = True
                        mx = max(0, min(evenement.pos[0], max(0, lw - menu_w)))
                        my = max(0, min(evenement.pos[1], max(0, lh - menu_h)))
                        position_menu = (mx, my)
                        self.menu_contextuel.fill(GRIS)
                        self.menu_contextuel.blit(self.texte_fermer, (10, 5))
                        label = "Retour menu" if attract_mode else "Mode attract"
                        self.menu_contextuel.blit(
                            self.police.render(label, True, BLANC), (10, 35)
                        )
                        self.menu_contextuel.blit(self.texte_options, (10, 65))
                        self.menu_contextuel.blit(self.texte_apropos, (10, 95))
                    elif evenement.button == 1 and afficher_menu:
                        rect_menu = pygame.Rect(position_menu, (menu_w, menu_h))
                        if rect_menu.collidepoint(evenement.pos):
                            rel_y = evenement.pos[1] - position_menu[1]
                            if rel_y < 30:
                                en_cours = False
                            elif rel_y < 60:
                                attract_mode = not attract_mode
                                if attract_mode:
                                    video_attract, attract_image = self._charger_attract()
                                else:
                                    if video_attract is not None:
                                        video_attract.release()
                                        video_attract = None
                                    attract_image = None
                            elif rel_y < 90:
                                self._spawn_options()
                            else:
                                afficher_apropos = True
                        afficher_menu = False
                elif evenement.type == pygame.KEYDOWN:
                    if attract_mode:
                        attract_mode = False
                        if video_attract is not None:
                            video_attract.release()
                            video_attract = None
                        attract_image = None
                    else:
                        if evenement.key == t["haut"]:
                            self.direction_defilement = -1
                        elif evenement.key == t["bas"]:
                            self.direction_defilement = 1
                        elif evenement.key == t["gauche"]:
                            self.direction_defilement_horizontal = -1
                        elif evenement.key == t["droite"]:
                            self.direction_defilement_horizontal = 1
                        elif evenement.key == t["entree"]:
                            n = len(self.elements)
                            if n:
                                idx = max(0, min(self.element_selectionne, n - 1))
                                el = self.elements[idx]
                                if el.est_dossier:
                                    self.historique_chemins.append(self.chemin_actuel)
                                    self.chemin_actuel = os.path.join(self.chemin_actuel, el.fichier)
                                    self.elements = self._explorer_repertoire(self.chemin_actuel)
                                    self.element_selectionne = 0
                                    self.element_selectionne_float = 0.0
                                    self.direction_defilement = 0
                                    self.direction_defilement_horizontal = 0
                                    self.temps_defilement = 0.0
                                else:
                                    self.lancer_jeu(el.fichier, self.chemin_actuel)
                        elif evenement.key == t["retour"] and self.historique_chemins:
                            self.chemin_actuel = self.historique_chemins.pop()
                            self.elements = self._explorer_repertoire(self.chemin_actuel)
                            self.element_selectionne = 0
                            self.element_selectionne_float = 0.0
                            self.direction_defilement = 0
                            self.direction_defilement_horizontal = 0
                            self.temps_defilement = 0.0
                elif evenement.type == pygame.KEYUP:
                    if evenement.key in (t["haut"], t["bas"]):
                        self.direction_defilement = 0
                    elif evenement.key in (t["gauche"], t["droite"]):
                        self.direction_defilement_horizontal = 0

            th = self.offset_liste_y
            n = len(self.elements)

            if attract_mode:
                if video_attract is not None and self._opencv is not None:
                    ok, frame = video_attract.read()
                    if ok:
                        surf = _bgr_frame_to_surface(self._opencv, frame, lw, lh)
                        self.fenetre.blit(surf, (0, 0))
                    else:
                        video_attract.set(self._opencv.CAP_PROP_POS_FRAMES, 0)
                elif attract_image is not None:
                    self.fenetre.blit(attract_image, (0, 0))
            else:
                # Défilement vertical continu
                self.temps_defilement += temps_ecoule / 1000.0
                if self.temps_defilement > 1.0 / self.vitesse_defilement:
                    self.temps_defilement = 0.0
                    if n and self.direction_defilement:
                        self.element_selectionne = max(
                            0, min(self.element_selectionne + self.direction_defilement, n - 1)
                        )
                        self.element_selectionne_float = float(self.element_selectionne)

                # Défilement horizontal rapide
                if self.direction_defilement_horizontal != 0 and n:
                    self.element_selectionne_float += (
                        self.direction_defilement_horizontal * self.vitesse_h
                    )
                    self.element_selectionne_float = max(
                        0.0, min(self.element_selectionne_float, float(n - 1))
                    )
                    self.element_selectionne = int(self.element_selectionne_float)

                # Fond (vidéo, couleur ou image)
                if self.utiliser_video and self.video is not None and self._opencv is not None:
                    ok, frame = self.video.read()
                    if ok:
                        surf = _bgr_frame_to_surface(self._opencv, frame, lw, lh)
                        self.fenetre.blit(surf, (0, 0))
                    else:
                        self.video.set(self._opencv.CAP_PROP_POS_FRAMES, 0)
                elif self.fond_couleur is not None:
                    self.fenetre.fill(self.fond_couleur)
                elif self.fond is not None:
                    self.fenetre.blit(self.fond, (0, 0))
                else:
                    self.fenetre.fill(NOIR)

                self.fenetre.blit(self.header, (self.marge_header_x, self.marge_header_haut))

                max_l = self._max_lignes_visibles(lw, lh)
                pos_def = (
                    max(0, min(self.element_selectionne - max_l // 2, n - max_l))
                    if n and max_l
                    else 0
                )
                hi_surf = self._get_highlight_surface()

                if n == 0:
                    vide = self.police.render("Aucun jeu dans ce dossier", True, BLANC)
                    self.fenetre.blit(
                        vide, (lw // 2 - vide.get_width() // 2, max(th + 10, lh // 2 - 10))
                    )
                else:
                    for i in range(max_l):
                        idx = i + int(pos_def)
                        if 0 <= idx < n:
                            nom = self.elements[idx].nom
                            texte = self._render_tronque(nom, BLANC, lw - 20)
                            y_base = i * self.ligne_hauteur + th
                            rect = texte.get_rect(
                                center=(lw // 2, y_base + self.ligne_hauteur // 2)
                            )
                            if idx == self.element_selectionne:
                                self.fenetre.blit(hi_surf, (0, y_base))
                            self.fenetre.blit(texte, rect)

                # Pied de page + détails du jeu sélectionné
                if self.footer is not None:
                    self.fenetre.blit(self.footer, (0, lh - self.taille_footer_y))
                elif self.taille_footer_y > 0:
                    bande = pygame.Surface((lw, self.taille_footer_y), pygame.SRCALPHA)
                    bande.fill((0, 0, 0, 210))
                    self.fenetre.blit(bande, (0, lh - self.taille_footer_y))
                if self.afficher_details and self.taille_footer_y > 0 and n:
                    sel = (
                        self.elements[self.element_selectionne]
                        if 0 <= self.element_selectionne < n
                        else None
                    )
                    txt = self._details_texte(sel)
                    if txt:
                        surf = self._render_tronque(
                            txt, BLANC, lw - 12, font=self.police_details
                        )
                        y = lh - self.taille_footer_y + (self.taille_footer_y - surf.get_height()) // 2
                        self.fenetre.blit(surf, (lw // 2 - surf.get_width() // 2, max(lh - self.taille_footer_y, y)))

                # Message temporaire (erreur, info)
                if self._message and now < self._message_fin:
                    surf = self._render_tronque(self._message, BLANC, lw - 16)
                    pad = 4
                    box = pygame.Surface(
                        (surf.get_width() + 2 * pad, surf.get_height() + 2 * pad), pygame.SRCALPHA
                    )
                    box.fill((0, 0, 0, 210))
                    box.blit(surf, (pad, pad))
                    y_msg = max(th, lh - self.taille_footer_y - box.get_height() - 6)
                    self.fenetre.blit(box, ((lw - box.get_width()) // 2, y_msg))

            if afficher_apropos:
                self.fenetre.blit(self.info_apropos, (0, 0))
            if afficher_menu:
                self.fenetre.blit(self.menu_contextuel, position_menu)

            pygame.display.flip()
            frames += 1
            if max_frames is not None and frames >= max_frames:
                if screenshot_path:
                    try:
                        pygame.image.save(self.fenetre, screenshot_path)
                    except pygame.error as e:
                        print(f"Capture impossible : {e}")
                en_cours = False

        if self._mamewindow_proc is not None:
            _terminer_mamewindow()
        pygame.quit()
        if self.utiliser_video and self.video is not None:
            self.video.release()
        if video_attract is not None:
            video_attract.release()


def main() -> None:
    max_frames_env = os.environ.get("BIG_SCREEN_MAX_FRAMES", "").strip()
    max_frames = int(max_frames_env) if max_frames_env.isdigit() and int(max_frames_env) > 0 else None
    screenshot_path = os.environ.get("BIG_SCREEN_SCREENSHOT") or None
    app = BigScreenApp()
    app.run(max_frames=max_frames, screenshot_path=screenshot_path)


if __name__ == "__main__":
    main()
