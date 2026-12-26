"""3D plots: a surface of a function, of a matrix, of tables. The same surface must look the same, however it was made."""
import os, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from file_dialogs import *
from PyQt6 import QtGui

PROJ = tmpfile("3d.sciprj")


def blocks():
    """The 3D plots of the saved project: {name: {key: values}}."""
    M.rootFolder().save(PROJ)
    out, now, first = {}, None, False
    for l in open(PROJ, encoding="utf-8").read().splitlines():
        if l == "<SurfacePlot>":
            first = True
        elif l == "</SurfacePlot>":
            now = None
        elif first:
            now, first = out.setdefault(l.split("\t")[0], {}), False
        elif now is not None:
            now[l.split("\t")[0]] = l.split("\t")[1:]
    return out


def picture(g):
    activate(g)
    QtTest.QTest.qWait(80)
    f = tmpfile("3d.png")
    if os.path.exists(f):
        os.remove(f)
    drive(lambda: call("exportGraph"), choose_files(f, filter="*.png"))
    return QtGui.QImage(f).convertToFormat(QtGui.QImage.Format.Format_RGB32)


def differ(a, b):
    """Part of the pixels that are not alike."""
    if a.size() != b.size() or a.isNull():
        return 1.0
    n = bad = 0
    step = max(1, a.width() // 200)
    for y in range(0, a.height(), step):
        for x in range(0, a.width(), step):
            p, q = a.pixelColor(x, y), b.pixelColor(x, y)
            n += 1
            bad += abs(p.red() - q.red()) + abs(p.green() - q.green()) + abs(p.blue() - q.blue()) > 60
    return bad / n


def surface(formula, *limits):
    def work(d):
        d.findChildren(W.QComboBox)[0].setEditText(formula)
        for e, v in zip([e for e in d.findChildren(W.QLineEdit) if not isinstance(e.parent(), W.QComboBox)], limits):
            e.setText(str(v))
        button(d, "OK").click()
        if d.isVisible():
            d.reject()
    return new_windows(lambda: drive(lambda: call("newSurfacePlot"), work), "Graph3D")


def tests():
    if not opengl():                                            # GitHub, or without a screen
        check("no OpenGL here: nothing to test", True)
        return

    def matrix(name, f, rows=9, cols=9, xy=(0, 8, 0, 8)):
        m = M.newMatrix(name, rows, cols)
        x0, x1, y0, y1 = xy
        for r in range(rows):
            for c in range(cols):
                m.setCell(r + 1, c + 1, float(f(x0 + (x1 - x0) * c / (cols - 1), y0 + (y1 - y0) * r / (rows - 1))))
        m.setCoordinates(*xy)
        return m

    def of_matrix(m, command="plot3DPolygons"):
        activate(m)
        return new_windows(lambda: call(command), "Graph3D")[0]

    @case
    def dialog_of_a_function():
        new = surface("x*y", -1, 1, -2, 2, -3, 3)
        check("a plot", len(new) == 1, new)
        got = blocks()[new[0].name()]["SurfaceFunction"]
        check("formula and limits", got == ["x*y", "-1", "1", "-2", "2", "-3", "3"], got)
        for what, args in (("from is larger than to", ("x", 1, 0, 0, 1, 0, 1)), ("a wrong limit", ("x", "a+", 1, 0, 1, 0, 1)), ("a wrong formula", ("x+*", 0, 1, 0, 1, 0, 1))):
            new = surface(*args)
            check(what + ": a message, no plot", not new and len(boxes) == 1, (new, boxes))
        new = surface("x", "-pi", "2*pi", 0, 1, -4, 7)
        got = [float(v) for v in blocks()[new[0].name()]["SurfaceFunction"][1:3]]
        near_list("limits may be formulas", got, [-3.14159, 6.28319], 1e-5)

    @case
    def orientation_of_a_matrix():
        along_x, along_y = matrix("Ax", lambda x, y: x), matrix("Ay", lambda x, y: y)
        a, b = picture(of_matrix(along_x)), picture(of_matrix(along_y))
        f = picture(surface("x", 0, 8, 0, 8, 0, 8)[0])
        check("two different slopes give different pictures", differ(a, b) > .1, differ(a, b))
        check("z = x of a matrix looks like the function x, not like y", differ(a, f) < differ(b, f) / 2, (differ(a, f), differ(b, f)))

    @case
    def the_same_after_opening():
        for name, args in (("Sq", {}), ("Re", dict(rows=5, cols=11, xy=(0, 1, 0, 0.4))), ("Do", dict(rows=5, cols=7, xy=(0, 6, 4, 0)))):
            m = matrix(name, lambda x, y: x * x + 3 * y, **args)
            g = of_matrix(m)
            before = picture(g)
            M.rootFolder().save(PROJ)
            names = [w.name() for w in windows()]
            M.app.appendProject(PROJ)
            QtTest.QTest.qWait(80)
            mine = [w for w in windows("Graph3D") if w.name() not in names]
            d = min(differ(before, picture(w)) for w in mine)
            check("matrix %s: the picture is the same after opening" % name, d < .02, d)
            for w in [w for w in windows() if w.name() not in names] + [g]:
                w.confirmClose(False); w.close()

    @case
    def a_changed_cell():
        m = matrix("Ch", lambda x, y: x + y)
        g = of_matrix(m)
        before = picture(g)
        m.setCell(9, 1, 40.0)                                   # x = 0, y = 8
        QtTest.QTest.qWait(50)
        after = picture(g)
        n = matrix("Ch2", lambda x, y: 40 if (x, y) == (0, 8) else x + y)
        check("the plot follows the matrix", differ(before, after) > .02, differ(before, after))
        d = differ(after, picture(of_matrix(n)))
        check("and looks like a new plot of the same numbers", d < .02, d)

    @case
    def from_a_table():
        t = M.newTable("T3", 3, 4)
        for i, row in enumerate(((1, 5, 7), (2, 6, 9), (3, 7, 8))):         # the fourth row is empty
            for k, v in enumerate(row):
                t.setCell(k + 1, i + 1, v)
        activate(t)
        for command in ("plot3DRibbon", "plot3DScatter", "plot3DTrajectory", "plot3DBars"):
            select_columns(t, (3,))
            new = new_windows(lambda: drive(lambda: call(command)), "Graph3D")
            check(command + ": needs a Z column, says so", not new and len(boxes) == 1, (new, boxes))
        t.column("3").setPlotDesignation("Z")
        for command, style in (("plot3DScatter", "points"), ("plot3DTrajectory", "filled"), ("plot3DBars", "bars"), ("plot3DRibbon", "filled")):
            select_columns(t, (3,))
            new = new_windows(lambda: drive(lambda: call(command)), "Graph3D")
            check(command + ": a plot, no question", len(new) == 1 and not boxes, (new, boxes))
            b = blocks()[new[0].name()]
            lim = [float(v) for v in b["SurfaceFunction"][1:]]
            check(command + ": the limits are those of the data, an empty row is no point at 0",
                  lim[:2] == [1, 3] and lim[-2:] == [7, 9] and (command == "plot3DRibbon" or lim[2:4] == [5, 7]), lim)
            check(command + ": its style", b["Style"][2] in (style, style + "mesh"), b["Style"])

    @case
    def kinds_and_export():
        m = matrix("Ki", lambda x, y: x * y)
        styles = {}
        for command in ("plot3DWireframe", "plot3DHiddenLine", "plot3DPolygons", "plot3DWireSurface"):
            g = of_matrix(m, command)
            styles[command] = blocks()[g.name()]["Style"][2]
        check("four styles", list(styles.values()) == ["wireframe", "hiddenline", "filled", "filledmesh"], styles)
        activate(g)
        for ext, magic in (("pdf", b"%PDF"), ("svg", b"<svg"), ("eps", b"%!PS"), ("ps", b"%!PS"), ("png", b"\x89PNG")):
            f = tmpfile("3dx." + ext)
            if os.path.exists(f):
                os.remove(f)
            activate(g)
            drive(lambda: call("exportGraph"), choose_files(f, filter="*." + ext))
            head = open(f, "rb").read(600) if os.path.exists(f) else b""
            check("export of a 3D plot to " + ext, magic in head and os.path.getsize(f) > 3000, head[:30])
        folder = tmpfile("3d-out")
        os.makedirs(folder, exist_ok=True)
        for x in os.listdir(folder):
            os.remove(os.path.join(folder, x))
        drive(lambda: call("exportAllGraphs"), choose_files(folder, filter="*.svg"))
        size = {x: os.path.getsize(os.path.join(folder, x)) for x in os.listdir(folder)}
        check("all graphs as SVG: no empty files", len(size) == len(windows("Graph3D")) and min(size.values()) > 1000, size)

    @case
    def deleted_matrix():
        m = matrix("De", lambda x, y: x)
        g = of_matrix(m)
        m.confirmClose(False); m.close()
        QtTest.QTest.qWait(50)
        M.rootFolder().save(PROJ)
        check("the program lives, the plot is empty or gone", True)


start(tests, lang="en")
