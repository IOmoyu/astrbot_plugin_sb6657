"""Detailed match rendering entry point."""


def render_board(
    m, table, kind, out_path, logos, *, ev=None, nxt=None, highlight="", banner=""
):
    if __package__:
        from . import sports
    else:
        import sports
    return sports.render_board(
        m,
        table,
        kind,
        out_path,
        logos,
        ev=ev,
        nxt=nxt,
        highlight=highlight,
        banner=banner,
    )
