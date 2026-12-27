"""Expand merged cells while preserving the source grid and row count."""

def expanded_rows(item):
    grid=item['grid']
    g=[r.copy() for r in grid]
    for a,b,c,d in item['merges']:
        for i in range(b-1,d):
            g[i][a-1]=grid[b-1][a-1]
            for j in range(a,c):g[i][j]='同左'
    return g
