#https://pypi.org/project/fpdf/
from fpdf import FPDF

class PDF(FPDF):
    def header(self):
        self.set_font("Arial", "B", 14)
        self.cell(0, 10, "2200 Calorie North Indian-Style Fat-Loss Diet & Workout Plan", ln=True, align="C")
        self.ln(5)

    def section_title(self, title):
        self.set_font("Arial", "B", 12)
        self.set_fill_color(230, 230, 230)
        self.cell(0, 10, title, ln=True, fill=True)
        self.ln(2)

    def add_table(self, data, col_widths, align='L'):
        self.set_font("Arial", "", 10)
        for row in data:
            for datum, width in zip(row, col_widths):
                self.cell(width, 8, str(datum), border=1, align=align)
            self.ln()
def doPDF():
    pdf = PDF()
    pdf.add_page()

    # Section 1: Meal Plan
    pdf.section_title("Daily Meal Plan (2200 kcal / 150-180g Protein)")
    meal_data = [
        ["Time", "Meal", "Items", "Calories", "Protein"],
        ["7:00 AM", "Morning Drink", "Warm water + Lemon + Chia seeds (1 tsp)", "20", "0.5g"],
        ["8:30 AM", "Breakfast", "Oats (50g) + Milk (200ml) + 2 Eggs + 1 Apple", "400", "25g"],
        ["11:00 AM", "Snack", "Roasted chana (30g) + Green Tea", "160", "7g"],
        ["1:30 PM", "Lunch", "2 Roti + Chicken curry (150g) + Salad + Curd (100g)", "600", "40g"],
        ["4:30 PM", "Pre-workout", "Banana + Black coffee", "150", "1g"],
        ["6:00 PM", "Post-workout", "Whey protein (1 scoop) + 2 Boiled Eggs", "200", "28g"],
        ["8:00 PM", "Dinner", "Grilled Fish (150g) + Veggies + 1 Roti + Dal (100ml)", "500", "40g"],
        ["10:00 PM", "Optional", "Warm milk (100ml) + Haldi", "80", "6g"],
        ["", "", "TOTAL", "2210", "147–170g"]
    ]
    pdf.add_table(meal_data, [25, 30, 85, 25, 25])

    # Section 2: Weekly Workout Plan
    pdf.section_title("Weekly Workout Plan (Fat Loss + Muscle Retention)")
    workout_data = [
        ["Day", "Workout Focus", "Details"],
        ["Mon", "Upper Body Strength", "Bench Press, Row, Shoulder Press, Pushups, Triceps dips"],
        ["Tue", "Rest / Cardio", "30 mins brisk walk or light jog"],
        ["Wed", "Lower Body Strength", "Squats, Lunges, Romanian Deadlifts, Calf Raises"],
        ["Thu", "Rest / Core", "Plank, Leg Raises, Bicycle Crunches, Side Plank"],
        ["Fri", "Full Body + Conditioning", "Circuit: Burpees, Jump Squats, Pushups, Dumbbell Rows"],
        ["Sat", "Rest or Walk", "Leisure walk or light yoga"],
        ["Sun", "Stretch + Recovery", "Stretching, foam rolling, light yoga"]
    ]
    pdf.add_table(workout_data, [25, 50, 115])

    # Section 3: Weekly Grocery List
    pdf.section_title("Weekly Grocery List")
    pdf.set_font("Arial", "", 10)
    groceries = """\
    Protein: Chicken (1kg), Fish (500g), Eggs (12), Curd (500g), Milk (2L), Dal (500g), Whey protein
    Carbs: Whole wheat flour (1kg), Oats (300g), Banana (6), Apple (4), Brown rice (500g)
    Fats: Chia seeds, Ghee, Cooking oil (olive/mustard)
    Vegetables: Onion, Tomato, Cucumber, Carrot, Spinach, Cauliflower, Beans, etc.
    Spices: Turmeric, Jeera, Dhania, Garam Masala, Black pepper
    Others: Green tea, Lemon, Chana, Salt, Tea/Coffee"""
    pdf.multi_cell(0, 8, groceries)

    pdf_output_path = "2200_calorie_diet_and_workout_plan.pdf"
    pdf.output(pdf_output_path)
    pdf_output_path
    
def doPdf1():
    from fpdf import FPDF

    class SamplePDF(FPDF):
        def header(self):
            self.set_font("Arial", "B", 16)
            self.set_text_color(50, 50, 150)
            self.cell(0, 10, "Sample PDF Document", ln=True, align="C")
            self.ln(10)

        def footer(self):
            self.set_y(-15)
            self.set_font("Arial", "I", 10)
            self.set_text_color(128)
            self.cell(0, 10, f"Page {self.page_no()}", align="C")

        def add_section(self, title, content):
            self.set_font("Arial", "B", 14)
            self.set_text_color(0, 0, 0)
            self.cell(0, 10, title, ln=True)
            self.ln(5)
            self.set_font("Arial", "", 12)
            self.set_text_color(80, 80, 80)
            self.multi_cell(0, 10, content)
            self.ln(10)

    pdf = SamplePDF()
    pdf.add_page()

    # Add a title section
    pdf.add_section("Introduction", "This is a sample PDF document created using the FPDF library in Python. "
                                     "It demonstrates how to create headers, footers, and sections with styled text.")

    # Add another section
    pdf.add_section("Features", "1. Custom headers and footers\n"
                                 "2. Multi-line text support\n"
                                 "3. Easy-to-use API for creating PDFs\n"
                                 "4. Support for various fonts and styles")

    # Add a closing section
    pdf.add_section("Conclusion", "FPDF is a powerful and lightweight library for generating PDF documents. "
                                   "With its simple API, you can create professional-looking PDFs with ease.")

    pdf.output("sample_beautiful.pdf")

if __name__ == "__main__":
    
    doPdf1()