import argparse
import json
import matplotlib.pyplot as plt
from pathlib import Path
from typing import Dict, Tuple, List, Optional

class Line:

    def __init__(self, x1: float, y1: float, x2: float, y2: float):
        self.x1, self.x2, self.y1, self.y2 = x1, x2, y1, y2
        self.slope, self.intercept = self._slope_and_intercept()

    def _slope_and_intercept(self) -> Tuple[float, float]:
        """Calculates the slope and the y-intercept of a line, given two points."""
        if self.x2 == self.x1:
            raise ValueError(f"Vertical line detected: x1={self.x1}, x2={self.x2}")
        
        _slope = (self.y2 - self.y1) / (self.x2 - self.x1)
        # y = mx + b, so b = y - mx
        _intercept = self.y1 - _slope * self.x1
        return (_slope, _intercept)

    def find_intersection(self, other_line: 'Line') -> Optional[Tuple[float, float]]:
        """Finds the intersection point between two lines without modifying the line."""
        if abs(self.slope - other_line.slope) < 1e-10:
            # Lines are parallel or nearly parallel
            return None
        
        x_intersect = (other_line.intercept - self.intercept) / (self.slope - other_line.slope)
        y_intersect = self.slope * x_intersect + self.intercept
        return (x_intersect, y_intersect)
    
    def update_endpoint(self, x: float, y: float) -> None:
        """Updates the endpoint (x2, y2) of the line."""
        self.x2 = x
        self.y2 = y

class Material:

    def __init__(self, name: str, color: str, gap: float, subst: Dict, 
                 interst: Dict, x_abs_min: float, x_abs_max: float):
        self.name = name
        self.color = color
        self.gap = gap
        self.subst_lines_list = self.get_lines(subst)
        self.interst_lines_list = self.get_lines(interst)
        self.adjust_line_limits(x_abs_min, x_abs_max)
        
    def get_lines(self, ensemble: Dict) -> List[Line]:
        """Converts dictionary of line coordinates to Line objects."""
        _temp_list = []
        for _, l in ensemble.items():
            if len(l) != 4:
                raise ValueError(f"Line data must have 4 values, got {len(l)}")
            _temp_list.append(Line(l[0], l[1], l[2], l[3]))
        return _temp_list
    
    def adjust_line_limits(self, abs_min: float, abs_max: float) -> None:
        """Adjusts line segments to fit within absolute x-limits and connect at intersections."""
        if not self.subst_lines_list or not self.interst_lines_list:
            return
        
        # Adjust first line start points to abs_min
        self.subst_lines_list[0].x1 = abs_min
        self.subst_lines_list[0].y1 = (self.subst_lines_list[0].slope * abs_min + 
                                        self.subst_lines_list[0].intercept)
        self.interst_lines_list[0].x1 = abs_min
        self.interst_lines_list[0].y1 = (self.interst_lines_list[0].slope * abs_min + 
                                          self.interst_lines_list[0].intercept)
        
        # Adjust last line end points to abs_max
        self.subst_lines_list[-1].x2 = abs_max
        self.subst_lines_list[-1].y2 = (self.subst_lines_list[-1].slope * abs_max + 
                                         self.subst_lines_list[-1].intercept)
        self.interst_lines_list[-1].x2 = abs_max
        self.interst_lines_list[-1].y2 = (self.interst_lines_list[-1].slope * abs_max + 
                                           self.interst_lines_list[-1].intercept)
        
        # Connect consecutive lines at their intersections
        for l in range(len(self.subst_lines_list) - 1):
            intersection = self.subst_lines_list[l].find_intersection(self.subst_lines_list[l+1])
            if intersection:
                x_int, y_int = intersection
                self.subst_lines_list[l].update_endpoint(x_int, y_int)
                self.subst_lines_list[l+1].x1 = x_int
                self.subst_lines_list[l+1].y1 = y_int
        
        for l in range(len(self.interst_lines_list) - 1):
            intersection = self.interst_lines_list[l].find_intersection(self.interst_lines_list[l+1])
            if intersection:
                x_int, y_int = intersection
                self.interst_lines_list[l].update_endpoint(x_int, y_int)
                self.interst_lines_list[l+1].x1 = x_int
                self.interst_lines_list[l+1].y1 = y_int

class Graph:

    def __init__(self, filename: str):
        self.filename = Path(filename)
        self.materials_list: List[Material] = []
        self.title = ""
        self.x_min, self.x_max, self.y_min, self.y_max = 0.0, 0.0, 0.0, 0.0
        self.read_file(self.filename)
        self.draw_and_save(self.filename.stem)

    def read_file(self, filename: Path) -> None:
        """Reads and parses JSON configuration file."""
        try:
            with open(file=filename, mode="r", encoding="utf-8") as read_file:
                data = json.load(read_file)
        except FileNotFoundError:
            print(f"Error: File '{filename}' not found.")
            raise
        except json.JSONDecodeError as e:
            print(f"Error: Invalid JSON format in '{filename}': {e}")
            raise
        except Exception as e:
            print(f"Error reading file: {e}")
            raise
        
        # Validate required fields
        required_fields = ["title", "x_min", "x_max", "y_min", "y_max", "materials"]
        for field in required_fields:
            if field not in data:
                raise ValueError(f"Missing required field: {field}")
        
        self.title = data["title"]
        self.x_min, self.x_max = float(data["x_min"]), float(data["x_max"])
        self.y_min, self.y_max = float(data["y_min"]), float(data["y_max"])
        
        if self.x_min >= self.x_max or self.y_min >= self.y_max:
            raise ValueError("Invalid axis limits: min must be less than max")
        
        for m in data["materials"]:
            required_mat_fields = ["name", "color", "gap", "subst", "interst"]
            for field in required_mat_fields:
                if field not in m:
                    raise ValueError(f"Missing required material field: {field}")
            
            self.materials_list.append(
                Material(
                    name=m["name"],
                    color=m["color"],
                    gap=float(m["gap"]),
                    subst=m["subst"],
                    interst=m["interst"],
                    x_abs_min=self.x_min,
                    x_abs_max=self.x_max
                )
            )

    def draw_and_save(self, filename: str) -> None:
        """Creates and saves the plot."""
        plt.rcdefaults()
        plt.rcParams.update({
            'axes.labelsize': 18,
            'axes.labelweight': 'bold',
            'lines.linewidth': 1,
            'lines.color': '#526E48',
            'font.family': 'Montserrat', 
            'font.size': 18,
            'legend.frameon': False,
        })
        
        fig, ax = plt.subplots(figsize=(6, 6))
        plt.title(self.title)
        plt.xlim(self.x_min, self.x_max)
        plt.ylim(self.y_min, self.y_max)
        plt.xlabel(r"Fermi energy (eV)")
        plt.ylabel(r"formation energy (eV)")  # Fixed: was duplicate of xlabel
        
        for m in self.materials_list:
            # Draw vertical line at band gap
            ax.vlines(m.gap, self.y_min, self.y_max, color=m.color, 
                     alpha=0.8, linestyle="--", label=f"{m.name}")
            
            # Draw substitutional defect lines
            for l in m.subst_lines_list:
                ax.plot([l.x1, l.x2], [l.y1, l.y2], color=m.color, linewidth=1.5)
            
            # Draw interstitial defect lines
            for l in m.interst_lines_list:
                ax.plot([l.x1, l.x2], [l.y1, l.y2], color=m.color, linewidth=1.5)
        
        plt.legend()
        plt.tight_layout()
        plt.savefig(f"{filename}.svg", dpi=300, bbox_inches='tight')
        print(f"Graph saved as {filename}.svg")
        plt.show()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generate Fermi energy vs formation energy plots from JSON data."
    )
    parser.add_argument("-i", "--input", type=str, required=True,
                       help="The .json file containing all the data.")
    args = parser.parse_args()
    
    try:
        Graph(args.input)
    except Exception as e:
        print(f"Failed to generate graph: {e}")
        exit(1)