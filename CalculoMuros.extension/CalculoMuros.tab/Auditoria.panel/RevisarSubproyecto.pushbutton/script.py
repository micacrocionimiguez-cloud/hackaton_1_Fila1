# -*- coding: utf-8 -*-
import clr

clr.AddReference('RevitAPI')
clr.AddReference('RevitAPIUI')

from System.Collections.Generic import List
from Autodesk.Revit.DB import FilteredElementCollector, BuiltInCategory, OverrideGraphicSettings, Color, Transaction, BuiltInParameter, ElementId
from pyrevit import forms
from pyrevit import script

uidoc = __revit__.ActiveUIDocument
doc = uidoc.Document
view = doc.ActiveView

TARGET_WORKSET = "02_ARQ_Muros"

# 1. Obtener todos los muros en la vista activa (FilteredElementCollector en 'doc' inherentemente excluye vínculos)
muros_en_vista = FilteredElementCollector(doc, view.Id).OfCategory(BuiltInCategory.OST_Walls).WhereElementIsNotElementType()

# 2. Verificar si el proyecto tiene Subproyectos (Worksets) habilitados
if not doc.IsWorkshared:
    forms.alert("Este proyecto no tiene opciones compartidas (Worksets) habilitadas.", title="Auditoría de Subproyectos")
    script.exit()

muros_fuera_de_subproyecto = []

# 3. Filtrar los muros que no están en el subproyecto indicado
for muro in muros_en_vista:
    # EL parámetro ELEM_PARTITION_PARAM almacena el ID del subproyecto al que pertenece el elemento
    param_ws = muro.get_Parameter(BuiltInParameter.ELEM_PARTITION_PARAM)
    
    if param_ws:
        # Obtenemos el nombre del subproyecto como texto
        nombre_ws = param_ws.AsValueString()
        
        # Si no coincide (o es nulo), lo agregamos a la lista de "incorrectos"
        if nombre_ws != TARGET_WORKSET:
            muros_fuera_de_subproyecto.append(muro.Id)

# 4. Aplicar el color rojo a los muros incorrectos y seleccionarlos
if not muros_fuera_de_subproyecto:
    forms.alert("¡Todo excelente! Todos los muros locales visibles en esta vista pertenecen al subproyecto '{}'.".format(TARGET_WORKSET), title="Auditoría Perfecta")
else:
    # Definimos el color Rojo en la API de Revit (RGB)
    color_rojo = Color(255, 0, 0)
    
    # Creamos un objeto de sobrescritura de gráficos
    ogs = OverrideGraphicSettings()
    
    # Pintamos las líneas de proyección/corte de rojo
    ogs.SetProjectionLineColor(color_rojo)
    ogs.SetCutLineColor(color_rojo)
    
    # Si estamos en Revit 2019+ podemos pintar el fondo (surface y cut)
    try:
        ogs.SetSurfaceForegroundPatternColor(color_rojo)
        ogs.SetCutForegroundPatternColor(color_rojo)
    except:
        pass # Ignoramos si la versión de Revit es antigua y no soporta ForegroundPatternColor

    # Iniciamos la transacción para modificar el modelo
    t = Transaction(doc, "Auditoría: Marcar Muros en Rojo")
    t.Start()
    
    # Aplicar gráficos a cada muro
    for id_muro in muros_fuera_de_subproyecto:
        view.SetElementOverrides(id_muro, ogs)
        
    t.Commit()
    
    # 5. Seleccionamos los muros en pantalla
    lista_ids = List[ElementId](muros_fuera_de_subproyecto)
    uidoc.Selection.SetElementIds(lista_ids)
    
    # Mensaje de resultado
    mensaje = (
        "Se han encontrado {} muro(s) que NO están en el subproyecto '{}'.\n\n"
        "Se han sobrescrito sus gráficos a color ROJO en esta vista y se han seleccionado automáticamente."
    ).format(len(muros_fuera_de_subproyecto), TARGET_WORKSET)
    
    forms.alert(mensaje, title="Auditoría de Subproyectos: Muros Incorrectos")
