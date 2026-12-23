"""4.45.25 repro: saving a controller's address when its ports don't match
asks "Is that the right controller?". The question carries the
controller's name, and the box showed its text as HTML, so a name with
markup in it was drawn as markup. Prints BUG, or OK with --fixed.
Nothing is contacted."""
import html
import sys

fixed = "--fixed" in sys.argv
name = '<img src="x"><b>Front</b>'               # a controller's name, as Trimlight's cloud gives it


def server_warning(name):
    return f"The controller at 10.0.0.9 has 2 ports, not 4. Save it as {name}\u2019s address anyway?"


def confirm_box(title, body_html):
    """app.js confirmBox: the title is escaped, the body is HTML."""
    return f"<h2>{html.escape(title)}</h2><p>{body_html}</p>"


warn = server_warning(name)
box = confirm_box("Is that the right controller?", html.escape(warn) if fixed else warn)
drawn = "<img" in box or "<b>" in box
print(f"{'BUG' if drawn else 'OK'}: the name was {'drawn as markup' if drawn else 'shown as text'} in the box")
