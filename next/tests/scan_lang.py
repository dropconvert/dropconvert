"""How well pages in other languages are read with what this PC has: words right, and right but for accents."""
import io, tempfile, time, unicodedata, sys; from scan_make import *; sys.path.insert(0, ROOT); import dropconvert as c
TEXT = {
 "en": "The report covers every delivery made between January and March. Customers praised the clearer labels, while the drivers asked for wider shelves near the door. Please keep a copy of this letter for your records.",
 "fr": "Le rapport présente toutes les livraisons effectuées entre janvier et mars. Les clients ont apprécié les étiquettes plus claires, mais les chauffeurs ont demandé des étagères plus larges près de l'entrée. Veuillez conserver une copie de cette lettre où vous le souhaitez.",
 "de": "Der Bericht umfasst alle Lieferungen zwischen Januar und März. Die Kunden lobten die größeren Etiketten, während die Fahrer breitere Regale für die Tür wünschten. Bitte bewahren Sie eine Kopie dieses Schreibens für Ihre Unterlagen auf.",
 "es": "El informe incluye todas las entregas realizadas entre enero y marzo. Los clientes elogiaron las etiquetas más claras, pero los conductores pidieron estantes más anchos cerca de la entrada. Por favor, guarde una copia de esta carta para el próximo año.",
 "pt": "O relatório inclui todas as entregas feitas entre janeiro e março. Os clientes elogiaram as etiquetas mais claras, mas os motoristas pediram prateleiras mais largas perto da entrada. Não se esqueça de guardar uma cópia desta carta para a próxima reunião.",
 "it": "Il rapporto comprende tutte le consegne effettuate tra gennaio e marzo. I clienti hanno apprezzato le etichette più chiare, mentre gli autisti hanno chiesto scaffali più larghi vicino all'ingresso. Si prega di conservare una copia di questa lettera perché sarà utile."}
def page(t, turn=0):
    d = fitz.open(); p = d.new_page(width=612, height=792); p.insert_textbox((60, 80, 552, 740), t, fontsize=13, fontname="tiro"); return pic(d).rotate(turn, Image.BICUBIC, True, fillcolor=255)
bare = lambda s: "".join(ch for ch in unicodedata.normalize("NFD", s) if not unicodedata.combining(ch))
if __name__ == "__main__":
    t0 = time.time(); got = c.read_pictures([page(t, 1.5) for t in TEXT.values()], tempfile.mkdtemp(dir=T))
    for (k, t), (w, *_) in zip(TEXT.items(), got):
        g = [x[0] for x in w]; print("%s %3d%% right, %3d%% but for accents   %s" % (k, score(t.split(), g), score(bare(t).split(), [bare(x) for x in g]), " ".join(g)[:110]))
    print("%.1f s" % (time.time() - t0))
