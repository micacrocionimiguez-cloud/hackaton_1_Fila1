# -*- coding: utf-8 -*-
import clr

clr.AddReference('RevitAPI')
clr.AddReference('RevitAPIUI')

from Autodesk.Revit.DB import FilteredElementCollector, BuiltInCategory, SpatialElementGeometryCalculator, SpatialElementBoundaryOptions
from Autodesk.Revit.DB import HostObjectUtils, ShellLayerType
from pyrevit import forms

doc = __revit__.ActiveUIDocument.Document

# Factor de conversión de pies cuadrados a metros cuadrados
SQFT_A_SQM = 0.09290304

# --- PARÁMETROS PARA PINTURA Y PRESUPUESTO ---
RENDIMIENTO_M2_POR_LITRO = 10.0
PRECIO_POR_LITRO = 5.50

# --- RECOLECCIÓN DE DATOS ---
habitaciones = FilteredElementCollector(doc).OfCategory(BuiltInCategory.OST_Rooms).WhereElementIsNotElementType()
muros = FilteredElementCollector(doc).OfCategory(BuiltInCategory.OST_Walls).WhereElementIsNotElementType()

# Diccionario para almacenar m2 por habitación (Interior)
area_interior_por_habitacion_sqm = {}
area_total_interior_sqm = 0.0

# Variable para almacenar m2 exteriores (Exterior)
area_total_exterior_sqm = 0.0

# 1. CALCULAR ÁREAS INTERIORES POR HABITACIÓN
# Revit provee SpatialElementGeometryCalculator para extraer el área exacta de las caras de muro asociadas a cada habitación
calc_options = SpatialElementBoundaryOptions()

try:
    calculator = SpatialElementGeometryCalculator(doc, calc_options)
    
    for hab in habitaciones:
        if hab.Area > 0: # Habitación cerrada y colocada
            nombre_hab = "{} - {}".format(hab.Number, hab.Name)
            area_muros_hab_sqft = 0.0
            
            try:
                # Calcula la geometría tridimensional de la habitación
                results = calculator.CalculateSpatialElementGeometry(hab)
                room_solid = results.GetGeometry()
                
                # Iteramos sobre las caras sólidas de la habitación
                for face in room_solid.Faces:
                    # Obtenemos las sub-caras que intersectan con elementos de contorno
                    subfaces = results.GetBoundaryFaceInfo(face)
                    for subface in subfaces:
                        # Obtenemos el elemento que genera este contorno
                        elemento_limite = doc.GetElement(subface.SpatialBoundaryElement.HostElementId)
                        
                        # Si el elemento límite es un muro, sumamos el área de esta sub-cara exacta (ya sin puertas/ventanas)
                        if elemento_limite and elemento_limite.Category.Id.IntegerValue == int(BuiltInCategory.OST_Walls):
                            # El subface.GetSubface().Area devuelve la geometría neta de esa porción de muro dentro del cuarto
                            area_muros_hab_sqft += subface.GetSubface().Area
            except Exception as e:
                # Si una habitación tiene geometría muy compleja o no cerrada, puede fallar el calculador.
                pass
                
            if area_muros_hab_sqft > 0:
                area_m2 = area_muros_hab_sqft * SQFT_A_SQM
                area_interior_por_habitacion_sqm[nombre_hab] = area_m2
                area_total_interior_sqm += area_m2

finally:
    # Es importante hacer Dispose del calculador en memoria de C#
    if 'calculator' in locals() and calculator:
        calculator.Dispose()


# 2. CALCULAR ÁREAS EXTERIORES GLOBALES
# Para el exterior, volvemos a repasar todos los muros y sacamos la cara "Exterior"
for muro in muros:
    try:
        # Extraemos solo las caras exteriores
        caras_exteriores_ref = HostObjectUtils.GetSideFaces(muro, ShellLayerType.Exterior)
        
        for ref in caras_exteriores_ref:
            cara = muro.GetGeometryObjectFromReference(ref)
            if cara:
                area_total_exterior_sqm += (cara.Area * SQFT_A_SQM)
    except:
        pass

# --- CÁLCULO DE PRESUPUESTO ---
# Para interiores
litros_int = area_total_interior_sqm / RENDIMIENTO_M2_POR_LITRO
costo_int = litros_int * PRECIO_POR_LITRO

# Para exteriores
litros_ext = area_total_exterior_sqm / RENDIMIENTO_M2_POR_LITRO
costo_ext = litros_ext * PRECIO_POR_LITRO

# --- PREPARACIÓN DEL REPORTE ---
reporte = "CÁLCULO NETO DE MUROS Y PINTURA\n"
reporte += "(Se han descontado puertas y ventanas automáticamente)\n"
reporte += "="*45 + "\n\n"

reporte += "🔴 DESGLOSE INTERIOR POR HABITACIÓN:\n"
reporte += "-"*40 + "\n"
for nombre_hab, m2 in sorted(area_interior_por_habitacion_sqm.items()):
    reporte += "• {}: {:.2f} m²\n".format(nombre_hab, m2)

reporte += "-"*40 + "\n"
reporte += "TOTAL INTERIOR:\n"
reporte += "{:.2f} m² | {:.2f} Litros | ${:.2f}\n\n".format(area_total_interior_sqm, litros_int, costo_int)

reporte += "🔵 TOTAL EXTERIOR (Fachadas):\n"
reporte += "-"*40 + "\n"
reporte += "{:.2f} m² | {:.2f} Litros | ${:.2f}\n\n".format(area_total_exterior_sqm, litros_ext, costo_ext)

reporte += "="*45 + "\n"
reporte += "🟢 GRAN TOTAL DEL PROYECTO:\n"
reporte += "{:.2f} m² de muros a pintar\n".format(area_total_interior_sqm + area_total_exterior_sqm)
reporte += "{:.2f} Litros de pintura total\n".format(litros_int + litros_ext)
reporte += "Presupuesto estimado: ${:.2f}".format(costo_int + costo_ext)

forms.alert(reporte, title="Reporte Analítico de Pintura por Habitación")
