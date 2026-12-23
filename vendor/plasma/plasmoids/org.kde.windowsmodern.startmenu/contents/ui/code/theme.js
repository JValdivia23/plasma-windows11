/***************************************************************************
 *   License: GPL-3.0-or-later
 *   Author: Jeysef
 *
 *   Centralized color and opacity tokens for the start menu.
 *   Import as a namespace, e.g.:
 *       import "../code/theme.js" as Theme
 *   then reference values like Theme.buttonFlatBackgroundOpacity.
 ***************************************************************************/

.import "colorType.js" as ColorType

// Flat buttons / chips ("All apps", "Back", filter pills, shutdown split)
var buttonFlatBackgroundOpacity = 0.06;
var buttonFlatHoverOpacity      = 0.08;

// Raised / hover-filled controls (legacy AToolButton hover, list items)
var buttonHoverOpacity          = 0.08;

// Borders and dividers
var buttonBorderOpacity         = 0.08;
var buttonDividerOpacity        = 0.10;
var fieldBorderOpacity          = 0.12;
var popupBorderOpacity          = 0.10;
var separatorOpacity            = 0.09;
var headerSeparatorOpacity      = 0.08;

// Icons and text that are de-emphasized
var buttonChevronOpacity        = 0.70;
var dimmedIconOpacity           = 0.60;
var dimmedTextOpacity           = 0.60;
var disabledIconOpacity         = 0.40;

// List / drag states
var listItemCurrentOpacity      = 0.50;
var draggingOpacity             = 0.85;

// Whole-menu translucency modes (must match main.xml menuTranslucency enum)
var menuTranslucencyFollowTheme = 0;
var menuTranslucencyTranslucent = 1;
var menuTranslucencyOpaque      = 2;

// Convenience constants for fully visible / fully hidden states
var opacityFull   = 1.0;
var opacityHidden = 0.0;

// Scene-local menus use the parent's Acrylic after foreground occlusion.
// Use the same neutral tint color and tint opacity as the compositor's
// menu/tooltip brush in cornersEffect (dark #2C2C2C @ 0.50,
// light #FCFCFC @ 0.40), not the nearly clear LayerOnAcrylic fill.
// This remains an in-scene approximation of the native menu brush.
function isDark(color) { return ColorType.isDark(color); }
function menuSurface(bg) { return ColorType.popupSurface(isDark(bg)); }
function menuAcrylicLayer(bg) { return isDark(bg) ? "#802C2C2C" : "#66FCFCFC"; }
function menuBorder(bg) { return ColorType.cardBorder(isDark(bg)); }

