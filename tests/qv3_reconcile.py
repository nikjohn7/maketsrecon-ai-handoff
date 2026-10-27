"""Canonical reconstruction of recorded decisions, never model judgments.

This dataset has only singleton distinct near-leaf groups and one same-view
two-member merge. Any ambiguous match or new group shape fails visibly. The
saved final output is not consulted until the test compares the replay result.
"""
from collections import Counter

from tests.qv3_support import assert_rows


def scope_replayer(audit):
    from marketsrecon import reconcile as r

    def recorded(groups, **kwargs):
        verdicts, seen = {}, set()
        for index, group in enumerate(groups):
            # Exact groups can contain two distinct source claims with the
            # same view. Require every original member to map uniquely too.
            hits = []
            for member in group:
                matching = [(i, row) for i, row in enumerate(audit) if
                            (row["Firm"], row["Sub-Asset Class"], row["row_source"], row["row_view"], row["row_date"])
                            == (member.firm, member.leaf, member.source_title, member.view, member.date)]
                assert len(matching) == 1, "D10 scope member mapping is ambiguous/unavailable"
                i, row = matching[0]
                assert i not in seen, "D10 repeated scope member"
                seen.add(i)
                hits.append(row)
            choices = {(row["scope_verdict"], row["scope_reason"]) for row in hits}
            assert len(choices) == 1, "D10 scope verdicts disagree within group"
            verdicts[index] = r.Verdict(*next(iter(choices)))
        assert seen == set(range(len(audit))), "D10 unconsumed scope audit entries"
        return verdicts

    return recorded


def nearleaf_replayer(audit, taxonomy):
    from marketsrecon import reconcile as r

    def recorded(clusters, **kwargs):
        verdicts, seen = {}, set()
        for ci, cluster in enumerate(clusters):
            hits = []
            for ri, member in enumerate(cluster.rows):
                matching = [(i, row) for i, row in enumerate(audit) if
                            (row["Firm"], row["original_leaf"], row["row_view"], row["row_source"], row["row_date"])
                            == (member.firm, member.leaf, member.view, member.source_title, member.date)]
                assert len(matching) == 1, "D10 near-leaf member mapping is ambiguous/unavailable"
                i, row = matching[0]
                assert i not in seen, "D10 repeated near-leaf member"
                seen.add(i)
                hits.append((ri, row))
            kept = [(ri, row) for ri, row in hits if row["mapping_action"] == "kept"]
            merge = [(ri, row) for ri, row in hits if row["mapping_action"] != "kept"]
            assert all(row["relationship_verdict"] == "distinct" for _, row in kept), "D10 unsupported singleton judgment"
            groups = [r.NearLeafGroup((ri,), row["relationship_verdict"], None, None,
                                      row["mapping_reason"]) for ri, row in kept]
            if merge:
                assert len(merge) == 2, "D10 ambiguous merge partition"
                assert Counter(row["mapping_action"] for _, row in merge) == {"winner": 1, "merged": 1}
                assert {row["relationship_verdict"] for _, row in merge} == {"same_claim"}
                assert len({row["canonical_leaf"] for _, row in merge}) == 1
                assert len({row["mapping_reason"] for _, row in merge}) == 1
                # A conflicting-view merge needs the original model-chosen
                # primary. It is outside this recoverable dataset boundary.
                assert len({row["row_view"] for _, row in merge}) == 1, "D10 unrecorded conflicting-view primary"
                winner = next(ri for ri, row in merge if row["mapping_action"] == "winner")
                row = merge[0][1]
                groups.append(r.NearLeafGroup(tuple(ri for ri, _ in merge), "same_claim",
                                             row["canonical_leaf"], winner, row["mapping_reason"]))
            assert sorted(ri for group in groups for ri in group.member_row_ids) == list(range(len(cluster.rows)))
            verdicts[ci] = r.NearLeafVerdict(tuple(groups))
            applied = r.apply_cluster(cluster, verdicts[ci], taxonomy)
            assert_rows([r._audit_to_row(a) for a in applied.audits],
                        [row for _, row in hits], context="D10 reconstructed near-leaf decisions")
        assert seen == set(range(len(audit))), "D10 unconsumed near-leaf audit entries"
        return verdicts

    return recorded
