"""Inline SVG: Strands Box trusted process vs sandbox (how it works)."""


def box_svg() -> str:
    L = []
    a = L.append
    a('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1160 500" role="img" aria-label="Strands Box: trusted process vs sandbox">')
    a('<style>text{font-family:Inter,"PingFang SC","Microsoft YaHei",sans-serif}.t{font-size:15px;font-weight:700;fill:#0f172a}'
      '.s{font-size:12px;fill:#475569}.z{font-size:15px;font-weight:800}.m{font-family:"JetBrains Mono",Menlo,monospace;font-size:11.5px;fill:#0f172a}</style>')
    a('<defs>')
    for n, c in (("b", "#2563eb"), ("o", "#ea580c"), ("g", "#059669"), ("r", "#dc2626"), ("k", "#64748b")):
        a(f'<marker id="a{n}" markerWidth="9" markerHeight="7" refX="8" refY="3.5" orient="auto"><polygon points="0 0, 9 3.5, 0 7" fill="{c}"/></marker>')
    a('</defs>')
    a('<rect x="10" y="10" width="1140" height="480" rx="16" fill="#ffffff" stroke="#cbd5e1" stroke-dasharray="6,4"/>')
    a('<text x="26" y="34" class="s" style="font-weight:700">一台主机 / AgentCore Runtime 的一个会话 microVM（本地 agentcore dev 时就是你的电脑）</text>')

    def box(x, y, w, h, title, sub=None, fill="#fff", stroke="#cbd5e1", tc=None, sw=1.3):
        a(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')
        ty = y + h / 2 + (-3 if sub else 5)
        a(f'<text x="{x + w / 2}" y="{ty}" text-anchor="middle" class="t"' + (f' style="fill:{tc}"' if tc else '') + f'>{title}</text>')
        if sub:
            a(f'<text x="{x + w / 2}" y="{ty + 17}" text-anchor="middle" class="s">{sub}</text>')

    # zones
    a('<rect x="30" y="50" width="330" height="420" rx="14" fill="#fff7f7" stroke="#f87171" stroke-width="2" stroke-dasharray="8,5"/>')
    a('<text x="46" y="76" class="z" fill="#dc2626">① 沙箱：Agent 进程（不可信）</text>')
    a('<text x="46" y="95" class="s">Linux namespaces + seccomp 隔离</text>')
    a('<rect x="430" y="50" width="440" height="420" rx="14" fill="#eff6ff" stroke="#2563eb" stroke-width="2"/>')
    a('<text x="446" y="76" class="z" fill="#1d4ed8">② Box 可信进程（沙箱外）</text>')
    a('<text x="446" y="95" class="s">持有策略、事件历史和真实凭证；在沙箱外，Agent 无法直接访问</text>')
    a('<rect x="910" y="50" width="220" height="420" rx="14" fill="#f8fafc" stroke="#94a3b8" stroke-width="1.5"/>')
    a('<text x="926" y="76" class="z" fill="#334155">③ 真实资源</text>')

    # arrows first (z-order below nodes)
    for y1, y2 in ((205, 132), (247, 186), (289, 240), (331, 294)):
        a(f'<path class="anim" d="M340,{y1} C395,{y1} 395,{y2} 448,{y2}" stroke="#2563eb" stroke-width="2" fill="none" marker-end="url(#ab)"/>')
    a('<text x="395" y="168" text-anchor="middle" class="s" style="font-weight:700;fill:#1d4ed8;font-size:11px">别名</text>')
    a('<text x="395" y="372" text-anchor="middle" class="s" style="font-weight:700;fill:#1d4ed8;font-size:11px">socket</text>')
    a('<text x="395" y="386" text-anchor="middle" class="s" style="font-weight:700;fill:#1d4ed8;font-size:11px">/ 代理</text>')
    for y1, y2 in ((132, 132), (186, 186), (240, 240), (294, 250)):
        a(f'<path d="M640,{y1} L668,{y2}" stroke="#ea580c" stroke-width="2" fill="none" marker-end="url(#ao)"/>')
    a('<path d="M760,260 L760,270" stroke="#ea580c" stroke-width="2" stroke-dasharray="3,2"/>')
    a('<path d="M760,316 L760,334" stroke="#64748b" stroke-width="1.6" stroke-dasharray="4,3" marker-end="url(#ak)"/>')
    a('<path class="anim" d="M850,135 L923,135" stroke="#059669" stroke-width="2" fill="none" marker-end="url(#ag)"/>')
    a('<path class="anim" d="M850,195 C885,195 885,203 923,203" stroke="#059669" stroke-width="2" fill="none" marker-end="url(#ag)"/>')
    a('<path class="anim" d="M850,235 C885,235 885,271 923,271" stroke="#059669" stroke-width="2" fill="none" marker-end="url(#ag)"/>')
    a('<path d="M850,252 C890,252 880,365 923,365" stroke="#dc2626" stroke-width="2" fill="none" stroke-dasharray="6,4" marker-end="url(#ar)"/>')
    a('<path d="M850,414 H892 V296 H923" stroke="#059669" stroke-width="1.6" fill="none" stroke-dasharray="4,3" marker-end="url(#ag)"/>')
    a('<text x="887" y="128" text-anchor="middle" class="s" style="fill:#059669;font-weight:700">permit</text>')
    a('<text x="887" y="322" text-anchor="middle" class="s" style="fill:#dc2626;font-weight:700">deny</text>')

    # sandbox contents
    box(50, 110, 290, 60, "OpenAI Agents SDK Agent", "LLM 决定调用哪个工具", fill="#dbeafe", stroke="#2563eb")
    for i, (t, s) in enumerate((("bash / sh", "run_shell 工具"), ("python3", "run_python 工具"), ("HTTPS 请求", "http_request 工具 / SDK"), ("MCP 调用", "（本 POC 未用）"))):
        y = 188 + i * 42
        a(f'<rect x="50" y="{y}" width="290" height="34" rx="17" fill="#ffffff" stroke="#93c5fd"/>')
        a(f'<text x="70" y="{y + 22}" class="t" style="font-size:13.5px">{t}</text>')
        a(f'<text x="325" y="{y + 22}" text-anchor="end" class="s">{s}</text>')
    a('<rect x="50" y="364" width="290" height="88" rx="9" fill="#ffffff" stroke="#fca5a5"/>')
    a('<text x="64" y="386" class="t" style="font-size:13.5px">环境变量里只有替身</text>')
    for i, line in enumerate(("GITHUB_TOKEN=strands_box_…", "AWS_ACCESS_KEY_ID=box-stand-in", "HTTPS_PROXY=http://127.0.0.1:…")):
        a(f'<text x="64" y="{406 + i * 16}" class="m">{line}</text>')

    # trusted process contents
    box(450, 110, 190, 44, "Strands Shell", "执行 bash 命令")
    box(450, 164, 190, 44, "Monty", "Box 内置 Python 子集")
    box(450, 218, 190, 44, "Egress 代理", "TLS 拦截 · 替换凭证")
    box(450, 272, 190, 44, "MCP broker", "代理 MCP 工具调用")
    a('<rect x="670" y="110" width="180" height="150" rx="10" fill="#ffedd5" stroke="#ea580c" stroke-width="1.6"/>')
    a('<text x="760" y="140" text-anchor="middle" class="t">Dogwood 策略引擎</text>')
    for i, line in enumerate(("forbid 命中 → 拒绝", "有 permit → 放行", "都没有 → 默认拒绝", "controls.dw · @id 规则")):
        a(f'<text x="760" y="{166 + i * 21}" text-anchor="middle" class="s" style="fill:#7c2d12">{line}</text>')
    box(670, 272, 180, 44, "共享事件历史", "时序规则查询“之前做过什么”", fill="#fef3c7", stroke="#f59e0b")
    box(660, 336, 190, 44, "决策记录", "→ CloudWatch Logs", fill="#f8fafc")
    box(450, 392, 400, 44, "真实凭证：AWS 签名 / API key", "在 AgentCore 上由 Box 网关 + AgentCore Identity 注入，不进沙箱", fill="#ecfdf5", stroke="#059669")

    # resources
    box(925, 110, 190, 50, "工作区文件", "只在授权路径内")
    box(925, 178, 190, 50, "Amazon Bedrock", "模型调用")
    box(925, 246, 190, 50, "GitHub · PyPI API", "经 Box 网关转发")
    box(925, 330, 190, 70, "✕ 未放行的动作", "不执行，返回错误（通常附规则 ID）", fill="#fef2f2", stroke="#dc2626", tc="#b91c1c")
    a('<text x="1020" y="438" text-anchor="middle" class="s">example.com、IMDS、rm、</text>')
    a('<text x="1020" y="455" text-anchor="middle" class="s">secrets/… 都在这里</text>')
    a('</svg>')
    return "\n".join(L)
