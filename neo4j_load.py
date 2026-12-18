"""Graph Neo4j mein daalna (AuraDB Free). PowerShell:
  $env:NEO4J_URI="neo4j+s://xxxx.databases.neo4j.io"; $env:NEO4J_USER="neo4j"; $env:NEO4J_PASS="password"
  python neo4j_load.py"""
import os, json
from neo4j import GraphDatabase
reps = json.load(open("data/extracted.json", encoding="utf-8"))
ana = json.load(open("data/analysis.json"))
camp_of = {rid: c["id"] for c in ana["campaigns"] for rid in c["report_ids"]}
ring_of = {c: r["ring_id"] for r in ana["rings"] for c in r["campaigns"]}
d = GraphDatabase.driver(os.environ["NEO4J_URI"], auth=(os.environ["NEO4J_USER"], os.environ["NEO4J_PASS"]))
with d.session() as s:
    s.run("MATCH (n) DETACH DELETE n")
    for r in reps:
        c = camp_of[r["id"]]
        s.run("MERGE (c:Campaign {id:$c}) MERGE (r:Report {id:$id}) SET r.source=$src MERGE (r)-[:IN_CAMPAIGN]->(c)", c=c, id=r["id"], src=r["source"])
        if c in ring_of: s.run("MERGE (g:Ring {id:$g}) MERGE (c:Campaign {id:$c}) MERGE (c)-[:PART_OF]->(g)", g=ring_of[c], c=c)
        for p in r["phones"]: s.run("MATCH (r:Report {id:$id}) MERGE (p:Phone {n:$n}) MERGE (r)-[:CONTACT]->(p)", id=r["id"], n=p[:4] + "XXX" + p[-4:])
        for w in r["wallets"]: s.run("MATCH (r:Report {id:$id}) MERGE (w:Wallet {n:$n}) SET w.provider=$pr MERGE (r)-[:PAYS_TO]->(w)", id=r["id"], n=w["number"][:4] + "XXX" + w["number"][-4:], pr=w["provider"])
print("Neo4j mein load ho gaya. Neo4j Browser mein ye query chalao:\n"
      "MATCH p=(g:Ring)<-[:PART_OF]-(c:Campaign)<-[:IN_CAMPAIGN]-(r:Report)-[:PAYS_TO]->(w:Wallet) RETURN p LIMIT 100\n"
      "Top wallets:  MATCH (w:Wallet)<-[:PAYS_TO]-(r:Report) RETURN w.n, count(r) AS reports ORDER BY reports DESC")
