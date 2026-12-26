"""Per-learner classroom policy. Observations are not proficiency scores."""
import re

SCENES = ["没有图", "兔子在院里，唯一的门开着", "兔子在院里，唯一的门锁了", "箱子很重"]


def initial():
    return dict(scene=0, seen=[0]*4, say=["等待老师发言"]*4,
                memory=[dict(turns=0, questions=0, attempts=0, hint=False,
                             pending=[], evidence="未观察") for _ in range(4)])


def choose(profiles, state, target, policy, n):
    if target >= 0:
        return [target], []
    if policy == "all":
        return list(range(4)), []
    hands = [i for i,p in enumerate(profiles)
             if p["w"] == 2 or (p["w"] == 1 and n % 2 == 1)]
    hands.sort(key=lambda i: (state["memory"][i]["turns"], -profiles[i]["w"], i))
    return hands[:1], hands


class StudentAgent:
    def __init__(self, index, profile, state):
        self.i, self.p, self.state = index, profile, state
        self.memory = state["memory"][index]

    def messages(self, history, q):
        p, m = self.p, self.memory
        prompt = (f"你是学中文的{p['name']}，母语{p['language']}，HSK {p['level']}。"
                  f"{p['trait']}。熟悉：{p['known']}。不熟悉：{p['unknown']}。"
                  f"上次表现：{m['evidence']}。待澄清：{'、'.join(m['pending'])}。"
                  "只说一句符合本人水平的自然反应或简短动作，不讲课，不替别人回答。")
        msgs = [dict(role="system", content=prompt)]
        for r in [r for r in history if self.i in r["ids"]][-6:]:
            msgs.extend([dict(role="user", content=r["q"]),
                         dict(role="assistant", content=r["state"]["say"][self.i])])
        return msgs + [dict(role="user", content=f"情境：{SCENES[self.state['scene']]}。老师：{q}")]

    def scripted(self, q):
        i, p, k = self.i, self.p, self.state["scene"]
        for word in re.split(r'[，、,\s]+', p["unknown"]):
            if word and word in q:
                return f"老师，“{word}”是什么意思？"
        if "搬" in q:
            return "他搬不动。" if "搬" in p["known"] else "一个人吗？"
        if "换个说法" in q and k in (1,2):
            if self.state["seen"][i] != 3:
                return "老师，能再举个例子吗？"
            return "它跑得掉！" if k == 1 else "它跑不掉！"
        if "补语" in q:
            return "我不太懂，能举例吗？"
        if re.search("听到|听见|哪个词", q):
            return ["跑，还有掉。","跑。","跑得掉。","我注意到你说了以为。"][i]
        if "以为" in q:
            return ["老师，他摔倒了吗？","请慢一点。","他已经跑掉了吗？","谁在说这句话？"][i]
        if k in (1,2):
            return ["能！","可以。","还没跑，但能出去。","应该可以。"][i] if k==1 else "不能，门锁了。"
        return "老师，可以换个说法吗？"

    def observe(self, text, q):
        m = self.memory
        m["turns"] += 1
        if re.search("[？?]|慢一点", text):
            m["questions"] += 1
            label = "疑似词义误解" if "摔倒" in text else "疑问或求助"
            if text not in m["pending"]:
                m["pending"] = (m["pending"]+[text[:80]])[-3:]
        elif re.search("跑得掉|跑不掉", text):
            if m["hint"] or re.search("跟读|跟我说|跑得掉|跑不掉",q):
                label = "提示后出现目标结构"
            else:
                label = "尝试使用目标结构，待核实"
                m["attempts"] += 1
        else:
            label = "已回应，理解待核实"
        m["evidence"] = label
        return label


def advance(room, turn, generate):
    history, profiles = room["history"], room["profiles"]
    from copy import deepcopy
    state = deepcopy(history[-1]["state"]) if history else initial()
    q = turn.q
    for pattern, scene in [("搬",3),("锁|门关",2),("门开",1),("以为",0)]:
        if re.search(pattern,q):
            state["scene"] = scene
            break
    ids,hands = choose(profiles,state,turn.target,turn.policy,len(history))
    notes = []
    for i in ids:
        if state["scene"] in (1,2):
            state["seen"][i] |= state["scene"]
        agent = StudentAgent(i,profiles[i],state)
        text = (agent.scripted(q) if room["engine"]=="rule" else
                generate(room["engine"],agent.messages(history,q)))
        state["say"][i] = text
        notes.append([i,agent.observe(text,q)])
    # Compare mode answers are simultaneous. Later turns can hear the example.
    if re.search("跟我说|跟读|跟我念",q) or any(
        re.search("跑得掉|跑不掉",state["say"][i]) for i in ids):
        for m in state["memory"]:
            m["hint"] = True
    return dict(q=q,ids=ids,hands=hands,notes=notes,state=state,mode=room["label"])
