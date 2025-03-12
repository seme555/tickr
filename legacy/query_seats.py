import os
from dotenv import load_dotenv
import psycopg2
from psycopg2.extras import RealDictCursor

# Load environment variables
load_dotenv()

# Get database connection string
DATABASE_URI = os.getenv('DATABASE_URI')

def query_seats_with_price_scale():
    try:
        # Connect to the database
        conn = psycopg2.connect(DATABASE_URI)
        cur = conn.cursor(cursor_factory=RealDictCursor)
        
        # SQL query
        query = """
        WITH section_counts AS (
            SELECT 
                section_id,
                COUNT(*) as total_seats,
                COUNT(*) FILTER (WHERE price_scale_id IS NULL) as null_price_scale_seats,
                COUNT(*) FILTER (WHERE price_scale_id IS NOT NULL) as valid_price_scale_seats
            FROM seats
            GROUP BY section_id
            ORDER BY section_id
        )
        SELECT 
            sc.section_id,
            sc.total_seats,
            sc.null_price_scale_seats,
            sc.valid_price_scale_seats,
            sec.code as section_code,
            sec.desc as section_description
        FROM section_counts sc
        LEFT JOIN sections sec ON sc.section_id = sec.id
        ORDER BY sc.section_id;
        """
        
        # Execute query
        cur.execute(query)
        
        # Fetch results
        results = cur.fetchall()
        
        # Print results
        print("\nSeat Distribution by Section:")
        print("-" * 80)
        print(f"{'Section ID':<10} {'Section Code':<15} {'Total Seats':<12} {'NULL Price Scale':<15} {'Valid Price Scale':<15} {'Section Description'}")
        print("-" * 80)
        
        for row in results:
            print(f"{row['section_id']:<10} {row['section_code']:<15} {row['total_seats']:<12} {row['null_price_scale_seats']:<15} {row['valid_price_scale_seats']:<15} {row['section_description']}")
        
        print("-" * 80)
        
        # Calculate totals
        total_seats = sum(row['total_seats'] for row in results)
        total_null = sum(row['null_price_scale_seats'] for row in results)
        total_valid = sum(row['valid_price_scale_seats'] for row in results)
        
        print(f"\nTotals:")
        print(f"Total seats: {total_seats}")
        print(f"Seats with NULL price_scale_id: {total_null}")
        print(f"Seats with valid price_scale_id: {total_valid}")
        print(f"Percentage of seats with NULL price_scale_id: {(total_null / total_seats * 100):.2f}%")
            
        return results
        
    except Exception as e:
        print(f"Error: {str(e)}")
        return None
        
    finally:
        if 'cur' in locals():
            cur.close()
        if 'conn' in locals():
            conn.close()

if __name__ == "__main__":
    query_seats_with_price_scale() 