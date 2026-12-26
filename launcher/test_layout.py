"""Textes et boutons entiers à la taille minimale de la fenêtre : tableau de bord, investigations, recherche.
Vraie fenêtre, base temporaire, aucun réseau, config.ini jamais lu ni écrit."""
import os
import tempfile
import time
import tkinter as tk
from tkinter import ttk

import osint_launcher as ol
import store
import theme


def walk(w):
    yield w
    for c in w.winfo_children():
        yield from walk(c)


def cut(top):
    """[(texte, pixels manquants)] des étiquettes et boutons affichés moins larges que leur contenu."""
    out = []
    for w in walk(top):
        if w.winfo_class() not in ('TLabel', 'TButton') or not w.winfo_manager():
            continue
        parent = w.nametowidget(w.winfo_parent())
        if not parent.winfo_viewable():
            continue
        limit = min(parent.winfo_rootx() + parent.winfo_width(), top.winfo_rootx() + top.winfo_width())
        shown = min(w.winfo_width(), limit - w.winfo_rootx()) if w.winfo_ismapped() else 0
        if w.winfo_reqwidth() - shown > 1:
            out.append((str(w.cget('text')), w.winfo_reqwidth() - shown))
    return out


def pump(top):
    for _ in range(6):
        top.update()
        time.sleep(0.02)


# --- theme.flow : passe à la ligne, revient sur une ligne, suit un bouton dont le texte change
root = tk.Tk()
root.geometry('600x200')
bar = ttk.Frame(root)
bar.pack(fill='x')
btns = [ttk.Button(bar, text=t) for t in ('Enregistrer', 'Archiver', 'Supprimer')]
theme.flow(bar)
pump(root)
assert len({b.winfo_y() for b in btns}) == 1 and not cut(root), cut(root)
one = bar.winfo_height()
root.geometry(f'{btns[0].winfo_reqwidth() + btns[1].winfo_reqwidth() + 20}x200')
pump(root)
assert btns[2].winfo_y() > btns[0].winfo_y() and bar.winfo_height() > one and not cut(root), cut(root)
root.geometry('600x200')
pump(root)
assert len({b.winfo_y() for b in btns}) == 1 and bar.winfo_height() == one
btns[0].configure(text='Enregistrer les modifications')
pump(root)
assert btns[1].winfo_x() >= btns[0].winfo_x() + btns[0].winfo_reqwidth()
root.destroy()

# --- vraie fenêtre à sa taille minimale
with tempfile.TemporaryDirectory() as tmp:
    store.DB_FILE = os.path.join(tmp, 'noctule.db')
    ol.settings.put = lambda *a, **k: None
    ol.settings.get = lambda *a, **k: ''
    ol.App.update_startup = lambda self: None
    db = store.Store(store.DB_FILE)
    inv = db.create('Exemple Société', 'example.com')
    app = ol.App(onboarding=False)
    app.set_active(inv)
    w, h = app.minsize()
    app.geometry(f'{w}x{h}')
    for name in ('dashboard', 'investigations'):
        app.show(name)
        pump(app)
        assert not cut(app.pages[name]), (name, cut(app.pages[name]))
    for tv in (app.pages['investigations'].tv, app.pages['dashboard'].inv_tv):
        assert sum(tv.column(c, 'width') for c in tv['columns']) <= tv.winfo_width(), 'colonne de la liste hors cadre'
    chart = app.pages['dashboard'].chart
    assert chart.bbox('all')[2] <= chart.winfo_width(), 'histogramme hors cadre'
    app.show('search')
    for cat in ol.CATEGORIES:
        app.search_category(cat)
        for i in range(app.tool_list.size()):
            app.tool_list.selection_clear(0, 'end')
            app.tool_list.selection_set(i)
            app.show_tool()
            pump(app)
            assert not cut(app), (app.current['name'], cut(app))
    app.destroy()
print('TEST LAYOUT OK')
