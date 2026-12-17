"""Membuat subset 26 buku + teks profil (hanya fakta dari CSV) + statistik."""
import pandas as pd, json
SRC = "data/books_new.csv"
SUBSET_TITLES = [
 "Journal of a Novel","Moon is Down, The","Winter of Our Discontent, The","Burning Bright",
 "Russian Journal, A","Once There Was a War",
 "Idea of Justice, The","Identity & Violence","Rationality & Freedom",
 "Great Indian Novel, The","India from Midnight to Milennium","Bookless in Baghdad",
 "Tao of Physics, The","Hidden Connections, The","Freakonomics","Superfreakonomics",
 "Last Mughal, The","Orientalism","Great War for Civilization, The","Scoop!",
 "Data Smart","Nature of Statistical Learning Theory, The","Signal and the Noise, The",
 "Fundamentals of Wavelets","Computer Vision, A Modern Approach","Econometric Analysis"]

def description(r):
    """Satu teks per buku; hanya fakta sah dari CSV (tanpa ringkasan karangan)."""
    return (f'Buku berjudul "{r.title}" ditulis oleh {r.author}. '
            f"Genre: {r.genre}; subgenre: {r.subgenre}. "
            f"Penerbit: {r.publisher}. Tinggi buku: {r.height} (satuan sesuai data sumber).")

def main():
    d = pd.read_csv(SRC)
    d.columns = ["title","author","genre","subgenre","height","publisher"]
    q = d.drop_duplicates("title", keep="first")
    s = q[q.title.isin(SUBSET_TITLES)].copy()
    assert len(s)==len(SUBSET_TITLES), set(SUBSET_TITLES)-set(s.title)
    s = s.sort_values(["author","title"]).reset_index(drop=True)
    s.insert(0,"book_id",[f"B{i+1:02d}" for i in range(len(s))])
    s["text_profile"] = s.apply(description, axis=1)
    s.to_csv("data/books_subset26.csv", index=False)
    vc = s.author.value_counts()
    st = {"rows_raw":len(d),"duplicate_titles":int(d.title.duplicated().sum()),
          "missing_author":int(d.author.isna().sum()),"missing_publisher":int(d.publisher.isna().sum()),
          "subset_books":len(s),"authors":int(s.author.nunique()),"genres":int(s.genre.nunique()),
          "subgenres":int(s.subgenre.nunique()),"publishers":int(s.publisher.nunique()),
          "books_per_author":vc.to_dict(),
          "same_author_pairs":int(sum(c*(c-1)//2 for c in vc))}
    json.dump(st, open("results/data_stats.json","w"), indent=2)
    print(json.dumps(st, indent=2)); print(s[["book_id","title","author","genre","subgenre","publisher","height"]].to_string())
if __name__=="__main__": main()
