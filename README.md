# glossa

Η ΓΛΩΣΣΑ του σχολείου σε Python, Jupyter και Google Colab, με μηνύματα λάθους στα ελληνικά.

Το πακέτο λέγεται `glossapp`. Τρέχει τα προγράμματα της ΓΛΩΣΣΑΣ όπως τα ορίζει το βιβλίο «Ανάπτυξη Εφαρμογών σε Προγραμματιστικό Περιβάλλον» της Γ' Λυκείου, και τα μεταφράζει σε Python.

## Δοκιμάστε το στο Colab

| | |
| --- | --- |
| Ταξινόμηση: η φωτογραφία της ομάδας | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/odychlapanis/glossa/blob/main/notebooks/fotografia.ipynb) |
| Ξεκίνημα: πρώτα προγράμματα, λάθη, ΓΛΩΣΣΑ++ | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/odychlapanis/glossa/blob/main/notebooks/ksekinima.ipynb) |

## Στο Colab ή στο Jupyter

Στο πρώτο κελί:

```
!pip install glossapp
import glossapp
```

Από εκεί και πέρα κάθε κελί είναι ΓΛΩΣΣΑ:

```
ΠΡΟΓΡΑΜΜΑ Εμβαδό
ΜΕΤΑΒΛΗΤΕΣ
  ΠΡΑΓΜΑΤΙΚΕΣ: ακτίνα
ΑΡΧΗ
  ΔΙΑΒΑΣΕ ακτίνα
  ΓΡΑΨΕ 'Εμβαδό: ', 3.14 * ακτίνα ^ 2
ΤΕΛΟΣ_ΠΡΟΓΡΑΜΜΑΤΟΣ
```

| Εντολή | Τι κάνει |
| --- | --- |
| `%glossa ΓΛΩΣΣΑ++` | ΓΛΩΣΣΑ++: η ΓΛΩΣΣΑ με λίστες, βιβλιοθήκες (numpy, scikit-learn) και κελιά Python ανάμεσα |
| `%glossa ΒΙΒΛΙΟ` | πίσω στη ΓΛΩΣΣΑ του βιβλίου |
| `%glossa PYTHON` | δείχνει την Python του τελευταίου κελιού |
| `%%glossa` | στην αρχή ενός κελιού: το κελί είναι ΓΛΩΣΣΑ |

## Στον υπολογιστή

```
pip install glossapp
glossapp run πρόγραμμα.glo          # τρέχει το πρόγραμμα
glossapp to-py πρόγραμμα.glo        # δείχνει την Python
glossapp run --plus πρόγραμμα.gpp   # ΓΛΩΣΣΑ++
glossapp from-py πρόγραμμα.py       # Python σε ΓΛΩΣΣΑ++
glossapp export *.glo --out windows/   # αρχεία για τους διερμηνείς των Windows
```

Με το `uv` δεν χρειάζεται εγκατάσταση: `uvx glossapp run πρόγραμμα.glo`.

## Η ΓΛΩΣΣΑ του βιβλίου

Η ΓΛΩΣΣΑ ακολουθεί το βιβλίο και, όπου το βιβλίο δεν λέει κάτι, τον Διερμηνευτή της ΓΛΩΣΣΑΣ, που χρησιμοποιούν οι εκπαιδευτικοί:

- κεφαλαία, πεζά και τόνοι δεν διαφέρουν, ούτε στις εντολές ούτε στα ονόματα,
- το ΓΡΑΨΕ βάζει κενό μόνο ανάμεσα σε δύο αριθμούς,
- οι πραγματικοί τυπώνονται με 2 δεκαδικά,
- οι πραγματικοί συγκρίνονται στρογγυλεμένοι στο 8ο δεκαδικό, οπότε το `0.1 + 0.2 = 0.3` είναι ΑΛΗΘΗΣ,
- τα ΗΜ, ΣΥΝ, ΕΦ δουλεύουν σε μοίρες.

Η πλήρης περιγραφή είναι στο [docs/SPEC.md](docs/SPEC.md) και η σύγκριση με το βιβλίο στο [docs/AUDIT.md](docs/AUDIT.md).

## Άδεια

MIT. Δεν περιέχει κείμενο ή κώδικα από τα σχολικά βιβλία.
