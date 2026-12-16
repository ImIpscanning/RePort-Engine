/* Original fixture (CC0) for global 1-D arrays, element assignment and hex literals. */
const int table[6] = {3, -1, 0x10, 0xff, 7};
int counts[4];
int hits;

int next_slot(void) {
    hits = hits + 1;
    return hits % 4;
}

int lookup(int i) { return table[i]; }

int accumulate(int n) {
    int i;
    int s = 0;
    for (i = 0; i < n; i++) {
        counts[next_slot()] += table[i % 6];
        s = s + counts[i % 4];
    }
    return s;
}

int get_count(int i) { return counts[i]; }
int get_hits(void) { return hits; }
