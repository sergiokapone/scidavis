"""The fit dialog, used as a user does: own functions, functions in functions, limits, constants, wrong input."""
import math, os, re, sys
sys.path.insert(0, os.environ["SCIDAVIS_TESTS_DIR"])
from file_dialogs import *

Q = QtTest.QTest


def tests():
    N = 41
    t = M.newTable("F", 3, N)
    for r in range(N):
        x = r / 4
        t.setCell(1, r + 1, x)
        t.setCell(2, r + 1, 3 * math.exp(-x / 2) + 1)
        t.setCell(3, r + 1, 2.5 * x - 4)
    w = M.plot(t, ("2", "3"), 1)
    w.show(); Q.qWait(30)

    class Fit:
        """The dialog and its parts, found by their titles."""

        def __init__(self, d):
            self.d = d
            pages = d.findChildren(W.QStackedWidget)[0]
            text = lambda b: b.text().replace("&", "")
            has = lambda p, t: any(text(b) == t for b in p.findChildren(W.QPushButton))
            ps = [pages.widget(i) for i in range(pages.count())]
            self.fit = [p for p in ps if has(p, "<< Edit function")][0]
            self.edit = [p for p in ps if has(p, "Fit >>")][0]
            self.category, self.functions = sorted(self.edit.findChildren(W.QListWidget), key=lambda l: l.item(0).text() != "User defined" if l.count() else True)
            self.use = self.edit.findChildren(W.QCheckBox)[0]
            self.name, self.params = [e for e in self.edit.findChildren(W.QLineEdit) if not isinstance(e.parent(), W.QSpinBox)]
            self.formula = [e for e in self.edit.findChildren(W.QTextEdit) if not e.isReadOnly()][-1]
            self.table = self.fit.findChildren(W.QTableWidget)[0]
            self.curve = [c for c in self.fit.findChildren(W.QComboBox) if c.findText("F_2") >= 0][0]
            self.method = [c for c in self.fit.findChildren(W.QComboBox) if "Nelder" in c.itemText(c.count() - 1)][0]
            free = [e for e in self.fit.findChildren(W.QLineEdit) if not isinstance(e.parent(), W.QSpinBox)]
            self.start, self.end, self.tolerance = free

        def press(self, page, title):
            button(page, title).click()

        def own(self, name, params, formula, save=False):
            self.category.setCurrentRow(0)
            self.use.setChecked(False)
            self.name.setText(name); self.params.setText(params); self.formula.setPlainText(formula)
            if save:
                self.press(self.edit, "Save")

        def start_values(self, *values):
            self.press(self.edit, "Fit >>")
            for i, v in enumerate(values):
                self.table.item(i, 1).setText(str(v))

        def result(self):
            """The parameters after the fit."""
            self.press(self.fit, "Fit")
            return [float(self.table.item(i, 1).text()) for i in range(self.table.rowCount())]

        def back(self):
            self.press(self.fit, "<< Edit function")

        def user(self):
            self.category.setCurrentRow(0)
            return [self.functions.item(i).text() for i in range(self.functions.count())]

    def dialog(work):
        """work(Fit); it runs outside of the timer that found the dialog: its own messages must be seen."""
        activate(w)
        got = []

        def later(d):
            f = Fit(d)
            QtCore.QTimer.singleShot(0, lambda: run(f))

        def run(f):
            try:
                work(f)
            except Exception as e:
                got.append(e)
            f.d.close()
        messages.clear()
        clean = QtCore.QTimer()

        def janitor():
            m = W.QApplication.activeModalWidget()
            if isinstance(m, W.QMessageBox):
                messages.append(m.text())
                m.close()
        clean.timeout.connect(janitor); clean.start(20)
        once = QtCore.QTimer(); once.setSingleShot(True)
        once.timeout.connect(lambda: later([d for d in W.QApplication.topLevelWidgets() if d.metaObject().className() == "FitDialog" and d.isVisible()][-1]))
        once.start(100)
        call("showFitDialog")
        for _ in range(300):
            if got or not any(d.metaObject().className() == "FitDialog" and d.isVisible() for d in W.QApplication.topLevelWidgets()):
                break
            Q.qWait(10)
        clean.stop()
        if got:
            raise got[0]

    @case
    def own_formula():
        def work(f):
            f.curve.setCurrentText("F_3")
            f.own("line", "a, b", "a*x+b")
            f.start_values(1, 1)
            near_list("a straight line", f.result(), [2.5, -4], 1e-6)
            f.table.item(0, 1).setText("1/2"); f.table.item(1, 1).setText("-2*pi")
            f.table.cellWidget(1, 2).setChecked(True)               # b is fixed
            f.press(f.fit, "Fit")
            X = [r / 4 for r in range(N)]
            want = sum(x * (2.5 * x - 4 + 2 * math.pi) for x in X) / sum(x * x for x in X)
            near("a constant may be an expression", float(f.table.item(0, 1).text()), want, 1e-6)
            f.table.cellWidget(1, 2).setChecked(False)
            f.start.setText("2"); f.end.setText("sqrt(25)")
            near_list("limits may be expressions", (f.table.item(1, 1).setText("0"), f.result())[1], [2.5, -4], 1e-6)
        dialog(work)
        check("no message", not messages, messages)

    @case
    def explanations():
        def work(f):
            page = [i for i in range(f.category.count()) if f.category.item(i).text() == "Basic"][0]
            f.category.setCurrentRow(page)
            shown = [e for e in f.edit.findChildren(W.QTextEdit) if e.isReadOnly()][0]
            wrong = []
            for i in range(f.functions.count()):
                f.functions.setCurrentRow(i)
                name, told = f.functions.item(i).text().split("(")[0], shown.toPlainText()
                if not told.startswith(name + "(") or name == "log" and "natural" not in told:
                    wrong.append((name, told))
            check("each function has its own explanation", f.functions.count() > 30 and not wrong, wrong)
            f.own("step", "a", "(x==1)?a:a", save=True)
            f.functions.setCurrentRow(f.user().index("step"))
            f.use.setChecked(True)
            check("a formula with == is not cut", f.formula.toPlainText() == "(x==1)?a:a", f.formula.toPlainText())
            f.functions.setCurrentRow(f.user().index("step"))
            f.press(f.edit, "Remove")
        dialog(work)
        check("no message", not messages, messages)

    @case
    def functions_in_functions():
        def work(f):
            check("no functions at first", f.user() == [], f.user())
            f.own("decay", "A, t", "A*exp(-x/t)", save=True)
            f.own("shifted", "A, t", "decay+0", save=True)
            f.own("third", "p", "p*x", save=True)
            check("the list of own functions", f.user() == ["decay", "shifted", "third"], f.user())
            f.curve.setCurrentText("F_2")
            f.own("sum", "A, t, y0", "shifted+y0")
            f.start_values(1, 1, 0)
            near_list("a function that uses a function that uses a function", f.result(), [3, 2, 1], 1e-3)
            f.back()
            f.category.setCurrentRow(0)
            f.functions.setCurrentRow(0)
            f.press(f.edit, "Remove")
            check("one is removed", f.user() == ["shifted", "third"], f.user())
            f.functions.setCurrentRow(1)
            f.use.setChecked(True)
            check("the others keep their parameters", (f.name.text(), f.params.text(), f.formula.toPlainText()) == ("third", "p", "p*x"),
                  (f.name.text(), f.params.text(), f.formula.toPlainText()))
            f.functions.setCurrentRow(0)
            check("these too", (f.name.text(), f.params.text()) == ("shifted", "A, t"), (f.name.text(), f.params.text()))
        dialog(work)
        check("no message", not messages, messages)
        dialog(lambda f: check("the list is kept for the next time", f.user() == ["shifted", "third"], f.user()))

    @case
    def what_is_refused():
        def work(f):
            for name, args in (("no formula", ("n", "a", "")), ("no name", ("", "a", "a*x")), ("no parameters", ("n", " , ", "x")), ("a built-in name", ("Boltzmann", "a", "a*x")),
                               ("uses itself", ("me", "a", "a*me"))):
                messages.clear()
                f.own(*args, save=True)
                check(name + ": a message, not saved", len(messages) == 1 and len(f.user()) == 2, (messages, f.user()))
            messages.clear()
            f.own("e", "a", "a*exp(x)", save=True)
            check("the name e is not in exp(x)", not messages and f.user()[-1] == "e", (messages, f.user()))
            f.curve.setCurrentText("F_3")
            f.own("line", "a, b", "a*x+b")
            f.start_values("", 1)
            for name, change, back in (("no first guess", lambda: None, lambda: f.table.item(0, 1).setText("abc+")),
                                       ("a wrong first guess", lambda: None, lambda: f.table.item(0, 1).setText("1")),
                                       ("from is after to", lambda: (f.start.setText("5"), f.end.setText("1")), lambda: (f.start.setText("0"), f.end.setText("10"))),
                                       ("a wrong limit", lambda: f.start.setText("two"), lambda: f.start.setText("0")),
                                       ("a wrong limit at the end", lambda: f.end.setText("5+"), lambda: f.end.setText("10")),
                                       ("tolerance above 1", lambda: f.tolerance.setText("2"), lambda: f.tolerance.setText("1e-4")),
                                       ("too few points", lambda: f.end.setText("0.1"), lambda: f.end.setText("10"))):
                messages.clear()
                change()
                before = w.activeLayer().numCurves()
                f.press(f.fit, "Fit")
                check(name + ": a message, no fit", len(messages) == 1 and w.activeLayer().numCurves() == before, messages)
                back()
            messages.clear()
            near_list("and the dialog still works", f.result(), [2.5, -4], 1e-6)
        dialog(work)

    @case
    def built_in():
        def work(f):
            f.category.setCurrentRow(1)
            names = [f.functions.item(i).text() for i in range(f.functions.count())]
            f.functions.setCurrentRow(names.index("ExpDecay1"))
            f.use.setChecked(True)
            f.curve.setCurrentText("F_2")
            f.start_values(1, 1, 0)
            got = dict(zip([p.strip() for p in f.params.text().split(",")], f.result()))
            check("ExpDecay1", abs(got["A"] - 3) < 1e-3 and abs(got["y0"] - 1) < 1e-3 and abs(got["t"] - 2) < 1e-3, got)
            f.back()
            f.own("mix", "A, t, y0, k", "ExpDecay1+k*0")
            f.start_values(1, 1, 0, 1)
            f.table.cellWidget(3, 2).setChecked(True)
            near_list("a built-in function in an own one", f.result()[:3], [3, 2, 1], 1e-3)
            f.back()
            f.press(f.edit, "Clear user list")
            check("the list is cleared", f.user() == [], f.user())
        dialog(work)


messages = []
start(tests, lang="en")
