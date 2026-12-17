from neo4j import GraphDatabase
from config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD

driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))

try:
    with driver.session() as session:
        # Test basic connectivity
        result = session.run("RETURN 1 AS healthy")
        print("Neo4j connectivity test: PASSED")
        print(f"Result: {result.single()}")
        
        # Check indexes
        result2 = session.run("SHOW INDEXES YIELD name, type, state, populationPercent")
        print("\nIndexes:")
        for row in result2:
            print(f"  {row['name']}: type={row['type']}, state={row['state']}, population%={row['populationPercent']}")
            
finally:
    driver.close()
    print("\nNeo4j driver closed")
