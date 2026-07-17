import sys
import pandas as pd

def main():
    fichier = sys.argv[1] if len(sys.argv) > 1 else "fichier.xlsx"
    df = pd.read_excel(fichier)
    print(df.head(10))

if __name__ == "__main__":
    main()
