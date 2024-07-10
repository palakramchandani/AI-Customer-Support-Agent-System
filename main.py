import openai
import json
from datetime import datetime
from typing import Dict, List, Optional
import sqlite3
from dataclasses import dataclass
import os
from dotenv import load_dotenv

load_dotenv()

@dataclass
class Ticket:
    id: str
    customer_id: str
    query: str
    category: str
    priority: str
    status: str
    timestamp: datetime
    response: str = ""

class CustomerSupportAgent:
    def __init__(self, api_key: str):
        self.client = openai.OpenAI(api_key=api_key)
        self.init_database()
        
    def init_database(self):
        """Initialize SQLite database for ticket tracking"""
        self.conn = sqlite3.connect('support_tickets.db')
        cursor = self.conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS tickets (
                id TEXT PRIMARY KEY,
                customer_id TEXT,
                query TEXT,
                category TEXT,
                priority TEXT,
                status TEXT,
                timestamp TEXT,
                response TEXT
            )
        ''')
        self.conn.commit()
    
    def categorize_query(self, query: str) -> Dict[str, str]:
        """Use AI to categorize and prioritize customer queries"""
        prompt = f"""
        Analyze this customer query and provide categorization:
        Query: "{query}"
        
        Return JSON with:
        - category: (order_issues, payment, delivery, account, product_info, refund, other)
        - priority: (high, medium, low)
        - sentiment: (positive, neutral, negative)
        - intent: (complaint, inquiry, request, compliment)
        
        High priority: urgent issues, angry customers, payment problems
        Medium priority: order updates, general complaints
        Low priority: general inquiries, product info
        """
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3
            )
            
            result = json.loads(response.choices[0].message.content)
            return result
        except:
            # Fallback categorization
            return {
                "category": "other",
                "priority": "medium",
                "sentiment": "neutral",
                "intent": "inquiry"
            }
    
    def generate_response(self, query: str, category: str, priority: str) -> str:
        """Generate contextual response based on query analysis"""
        
        # Knowledge base for different categories
        knowledge_base = {
            "order_issues": "For order-related issues, I can help you track your order, modify it, or resolve any problems.",
            "payment": "For payment issues, I can assist with failed transactions, refunds, or payment method updates.",
            "delivery": "For delivery queries, I can provide tracking information and estimated delivery times.",
            "refund": "I can help process your refund request and provide status updates.",
        }
        
        context = knowledge_base.get(category, "I'm here to help with your query.")
        
        prompt = f"""
        You are a helpful customer support agent for a food delivery platform like Zomato.
        
        Customer Query: "{query}"
        Category: {category}
        Priority: {priority}
        Context: {context}
        
        Generate a helpful, empathetic, and professional response. 
        - Be concise but comprehensive
        - Show empathy for customer concerns
        - Provide clear next steps when applicable
        - Match the tone to the priority level
        
        Response:
        """
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
                max_tokens=200
            )
            
            return response.choices[0].message.content.strip()
        except:
            return f"Thank you for contacting us regarding your {category} query. Our team will assist you shortly."
    
    def process_query(self, customer_id: str, query: str) -> Ticket:
        """Main function to process customer queries end-to-end"""
        
        # Step 1: Categorize and analyze query
        analysis = self.categorize_query(query)
        
        # Step 2: Generate response
        response = self.generate_response(
            query, 
            analysis['category'], 
            analysis['priority']
        )
        
        # Step 3: Create ticket
        ticket_id = f"TK_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{customer_id[:4]}"
        ticket = Ticket(
            id=ticket_id,
            customer_id=customer_id,
            query=query,
            category=analysis['category'],
            priority=analysis['priority'],
            status="resolved" if analysis['priority'] == "low" else "pending",
            timestamp=datetime.now(),
            response=response
        )
        
        # Step 4: Store in database
        self.store_ticket(ticket)
        
        return ticket
    
    def store_ticket(self, ticket: Ticket):
        """Store ticket in database"""
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO tickets VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            ticket.id,
            ticket.customer_id,
            ticket.query,
            ticket.category,
            ticket.priority,
            ticket.status,
            ticket.timestamp.isoformat(),
            ticket.response
        ))
        self.conn.commit()
    
    def get_analytics(self) -> Dict:
        """Generate support analytics"""
        cursor = self.conn.cursor()
        
        # Category distribution
        cursor.execute('SELECT category, COUNT(*) FROM tickets GROUP BY category')
        categories = dict(cursor.fetchall())
        
        # Priority distribution  
        cursor.execute('SELECT priority, COUNT(*) FROM tickets GROUP BY priority')
        priorities = dict(cursor.fetchall())
        
        # Status distribution
        cursor.execute('SELECT status, COUNT(*) FROM tickets GROUP BY status')
        statuses = dict(cursor.fetchall())
        
        total_tickets = sum(categories.values()) if categories else 0
        automation_rate = (statuses.get('resolved', 0) / total_tickets * 100) if total_tickets > 0 else 0
        
        return {
            "total_tickets": total_tickets,
            "automation_rate": f"{automation_rate:.1f}%",
            "category_breakdown": categories,
            "priority_breakdown": priorities,
            "status_breakdown": statuses
        }

# Demo Usage
def demo_support_system():
    """Demo function to test the support system"""
    
    # Initialize agent (you'll need to add your OpenAI API key)
    api_key = os.getenv('OPENAI_API_KEY', 'your-openai-api-key-here')
    agent = CustomerSupportAgent(api_key)    
    # Sample customer queries
    sample_queries = [
        ("CUST001", "My order is 2 hours late and the food is probably cold now. This is ridiculous!"),
        ("CUST002", "Can you help me get a refund for my last order? The restaurant cancelled it."),
        ("CUST003", "What are your delivery charges for orders above ₹500?"),
        ("CUST004", "My payment failed but amount was deducted from my account"),
        ("CUST005", "How do I change my delivery address for an ongoing order?")
    ]
    
    print("🤖 AI Customer Support Agent Demo")
    print("=" * 50)
    
    for customer_id, query in sample_queries:
        print(f"\n📝 Processing query from {customer_id}:")
        print(f"Query: {query}")
        
        ticket = agent.process_query(customer_id, query)
        
        print(f"📊 Analysis: {ticket.category} | {ticket.priority} | {ticket.status}")
        print(f"🤖 Response: {ticket.response}")
        print("-" * 50)
    
    # Show analytics
    analytics = agent.get_analytics()
    print(f"\n📈 Support Analytics:")
    print(f"Total Tickets: {analytics['total_tickets']}")
    print(f"Automation Rate: {analytics['automation_rate']}")
    print(f"Categories: {analytics['category_breakdown']}")

if __name__ == "__main__":
    demo_support_system()