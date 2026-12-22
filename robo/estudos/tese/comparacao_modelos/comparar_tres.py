"""Compara Qwen3 8B, Qwen3.5 9B e Gemini Helium com as leituras gravadas. Uso, na pasta robo/: uv run python estudos/tese/comparacao_modelos/comparar_tres.py"""
import json,random,sys
sys.path[0:0]=["estudos/tese"]
from comparacao_modelos.analisar import fracao, ERRADAS
D="dados/tese/comparacao_modelos/"; A="estudos/tese/comparacao_modelos/"
ch=json.load(open(D+"copia-qwen-gemini/chave.json")); le=json.load(open(D+"copia-qwen-gemini/leitura.json"))
it=[x|{"ficha":k,"nota":le["notas"][k]} for k,x in ch.items()]
F=json.load(open(D+"fichas-qwen3.5-9b.json")); L=json.load(open(A+"leitura_qwen3.5-9b.json"))
it+=[x|{"ficha":k,"nota":L["notas"][k]} for k,x in F.items()]
mf=set(le["motivo_falso"])|set(L["motivo_falso"])
M=["qwen3-8b","qwen3.5-9b","gemini-helium"]
def iv(itens,a,b,notas,nivel=0.975,v=10000):
    casos=sorted({x["caso"] for x in itens}); por={(m,c):[x for x in itens if x["modelo"]==m and x["caso"]==c] for m in(a,b) for c in casos}
    dif=lambda cs: fracao([x for c in cs for x in por[a,c]],notas)-fracao([x for c in cs for x in por[b,c]],notas)
    r=random.Random(0); s=sorted(dif([r.choice(casos) for _ in casos]) for _ in range(v)); q=(1-nivel)/2
    return "%+.0f [%+.0f, %+.0f]"%tuple(100*t for t in (dif(casos),s[int(q*v)],s[int((1-q)*v)-1]))
C=[x for x in it if x["tipo"]=="contrária"]; T=[x for x in it if x["tipo"]=="tese"]
for m in M:
    c=[x for x in C if x["modelo"]==m]; t=[x for x in T if x["modelo"]==m]
    print(m,"contrárias",len(c),{n:sum(x["nota"]==n for x in c) for n in("erro","força","discutível","certa","genérica")},"| erradas",sum(x["nota"] in ERRADAS for x in c),"sem disc",sum(x["nota"] in{"erro","força"} for x in c),"| teses erro",sum(x["nota"] in ERRADAS for x in t),"de",len(t),"| motivo falso",sum(x["ficha"] in mf for x in t),"de",sum(x["decisao"]=="Aguardar" for x in t))
    for b in("debate","unico"): print("   ",b,"erradas",sum(x["nota"] in ERRADAS for x in c if x["braco"]==b),"de",sum(x["braco"]==b for x in c))
for a,b,niv in(("qwen3.5-9b","qwen3-8b",0.975),("qwen3.5-9b","gemini-helium",0.95)):
    print(f"{a} - {b} ({niv:.1%}): erradas",iv(C,a,b,ERRADAS,niv),"| sem disc",iv(C,a,b,{"erro","força"},niv),"| certas",iv(C,a,b,{"certa"},niv),"| teses",iv(T,a,b,ERRADAS,niv))
