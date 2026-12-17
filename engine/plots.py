"""Small graphics that are computed, never drawn by hand or by an image model."""
import math

KAPPA = 12.0                      # valley: f = (x^2 + KAPPA * y^2) / 2
START = (-4.2, 1.25)
VIEW = (-4.9, 1.5, -1.75, 1.75)   # xmin, xmax, ymin, ymax


def trajectory(p):
    """Runs the update rules exactly as printed on the poster."""
    m, eta, mu = p["method"], float(p["eta"]), float(p.get("mu", 0))
    rho, b1, b2, eps = float(p.get("rho", 0)), float(p.get("beta1", 0)), float(p.get("beta2", 0)), 1e-8
    grad = lambda q: (q[0], KAPPA * q[1])
    th, v, s, mt = list(START), [0, 0], [0, 0], [0, 0]
    pts = [tuple(th)]
    for t in range(1, int(p["steps"]) + 1):
        g = grad([th[i] - eta * mu * v[i] for i in (0, 1)] if m == "nesterov" else th)
        for i in (0, 1):
            if m == "sgd":
                th[i] -= eta * g[i]
            elif m in ("momentum", "nesterov"):
                v[i] = mu * v[i] + g[i]
                th[i] -= eta * v[i]
            elif m == "rmsprop":
                s[i] = rho * s[i] + (1 - rho) * g[i] ** 2
                th[i] -= eta * g[i] / (math.sqrt(s[i]) + eps)
            elif m == "adam":
                mt[i] = b1 * mt[i] + (1 - b1) * g[i]
                s[i] = b2 * s[i] + (1 - b2) * g[i] ** 2
                th[i] -= eta * (mt[i] / (1 - b1 ** t)) / (math.sqrt(s[i] / (1 - b2 ** t)) + eps)
            else:
                raise ValueError(f"unknown plot method '{m}'")
        pts.append(tuple(th))
    return pts


def curve(p, w, h, c):
    """Plots one or two functions of x, e.g. {type: curve, f: '1/(1+exp(-x))', df: '...', x: [-5, 5], y: [-0.2, 1.2]}."""
    (x0, x1), (y0, y1) = [tuple(map(float, p[k])) for k in ("x", "y")]
    names = {k: getattr(math, k) for k in ("exp", "log", "sqrt", "sin", "cos", "tan", "tanh", "erf", "pi", "e")} | {"max": max, "min": min, "abs": abs}
    X, Y = lambda x: (x - x0) / (x1 - x0) * w, lambda y: (y1 - y) / (y1 - y0) * h
    out = [f'<rect width="{w}" height="{h}" fill="{c["light"]}"/>']
    for k in range(math.ceil(x0), math.floor(x1) + 1):
        out.append(f'<path d="M{X(k):.2f} 0V{h}" stroke="white" stroke-width=".35"/>')
    for k in range(math.ceil(y0), math.floor(y1) + 1):
        out.append(f'<path d="M0 {Y(k):.2f}H{w}" stroke="white" stroke-width=".35"/>')
    out.append(f'<path d="M0 {Y(0):.2f}H{w}M{X(0):.2f} 0V{h}" stroke="{c["deep"]}" stroke-width=".4" opacity=".55"/>')
    for key, dash, sw in (("ghost", "", 1.2), ("df", "1.6 1.3", .7), ("f", "", 1.05)):
        if key in p:
            code = compile(p[key], key, "eval")
            if set(code.co_names) - set(names) - {"x", "z"}:
                raise ValueError(f"unknown name in plot expression: {set(code.co_names) - set(names) - {'x', 'z'}}")
            runs = [[]]
            for i in range(241):
                x = x0 + (x1 - x0) * i / 240
                v = eval(code, {"__builtins__": {}}, names | {"x": x, "z": x})
                if runs[-1] and abs(v - runs[-1][-1][1]) > (y1 - y0) * .2:
                    runs.append([])          # a jump is a gap, not a steep line
                runs[-1].append((x, v))
            for run in runs:
                out.append(f'<polyline fill="none" stroke="{"#FFFFFF" if key == "ghost" else c["deep"]}" stroke-width="{sw}" stroke-dasharray="{dash}" stroke-linecap="round" stroke-linejoin="round" points="'
                           + " ".join(f"{X(a):.2f},{Y(b):.2f}" for a, b in run) + '"/>')
    return "".join(out)


def softmax(p, w, h, c):
    """Scores on the left, their softmax shares as bars, e.g. {type: softmax, z: [2, 1, 0.1]}."""
    z = [float(v) for v in p["z"]]
    total = sum(math.exp(v) for v in z)
    share = [math.exp(v) / total for v in z]
    out = [f'<rect width="{w}" height="{h}" fill="{c["light"]}"/>']
    txt = lambda x, y, s, size, extra="": f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" fill="{c["deep"]}" {extra}>{s}</text>'
    swash = 'font-family="Swash" font-style="italic" font-weight="700"'
    out += [txt(5.4, 5.6, "z", 5, swash + ' text-anchor="middle"'), txt(11, 5.6, "p", 5, swash)]
    top, row = 8.2, (h - 9.8) / len(z)
    for k, (a, b) in enumerate(zip(p["z"], share)):
        y, t = top + k * row, row * .66
        out.append(txt(5.4, y + t / 2 + 1.45, a, 4.2, 'font-family="Body" font-weight="800" text-anchor="middle"'))
        out.append(f'<rect x="11" y="{y:.2f}" width="{w - 13}" height="{t:.2f}" rx="1" fill="white" opacity=".6"/>')
        out.append(f'<rect x="11" y="{y:.2f}" width="{(w - 13) * b:.2f}" height="{t:.2f}" rx="1" fill="{c["deep"]}"/>')
        inside = b > .5
        out.append(f'<text x="{11 + (w - 13) * b + (-1 if inside else 1):.2f}" y="{y + t / 2 + 1.45:.2f}" font-size="4" font-family="Body" font-weight="800" '
                   f'text-anchor="{"end" if inside else "start"}" fill="{"white" if inside else c["deep"]}">{b * 100:.0f}%</text>')
    return "".join(out)


def svg(p, w, h, c):
    if p.get("type") == "softmax":
        return softmax(p, w, h, c)
    return curve(p, w, h, c) if p.get("type") == "curve" else valley(p, w, h, c)


def valley(p, w, h, c):
    """Valley seen from above with the path of the optimizer, as vector graphic (w, h in mm)."""
    x0, x1, y0, y1 = VIEW
    X, Y = lambda x: (x - x0) / (x1 - x0) * w, lambda y: (y1 - y) / (y1 - y0) * h
    sx, sy = w / (x1 - x0), h / (y1 - y0)
    out = [f'<rect width="{w}" height="{h}" fill="{c["light"]}"/>']
    for k, r in enumerate((4.4, 3.35, 2.4, 1.55, 0.8)):
        out.append(f'<ellipse cx="{X(0):.2f}" cy="{Y(0):.2f}" rx="{r * sx:.2f}" ry="{r / math.sqrt(KAPPA) * sy:.2f}" '
                   f'fill="white" fill-opacity=".34" stroke="{c["mid"]}" stroke-width=".28"/>')
    pts = [(X(a), Y(b)) for a, b in trajectory(p)]
    out.append('<polyline fill="none" stroke="%s" stroke-width=".62" stroke-linejoin="round" stroke-linecap="round" points="%s"/>'
               % (c["deep"], " ".join(f"{a:.2f},{b:.2f}" for a, b in pts)))
    out += [f'<circle cx="{a:.2f}" cy="{b:.2f}" r=".72" fill="{c["deep"]}"/>' for a, b in pts[1:]]
    a, b = pts[0]
    out.append(f'<circle cx="{a:.2f}" cy="{b:.2f}" r="1.5" fill="white" stroke="{c["deep"]}" stroke-width=".6"/>')
    star = " ".join(f"{X(0) + (2.1 if i % 2 == 0 else .95) * math.sin(i * math.pi / 5):.2f},"
                    f"{Y(0) - (2.1 if i % 2 == 0 else .95) * math.cos(i * math.pi / 5):.2f}" for i in range(10))
    out.append(f'<polygon points="{star}" fill="#FFC93C" stroke="{c["deep"]}" stroke-width=".35" stroke-linejoin="round"/>')
    return "".join(out)
